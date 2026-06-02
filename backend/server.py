from fastapi import FastAPI, APIRouter, HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import json
import logging
import uuid
import re
import urllib.parse
from pathlib import Path
from pydantic import BaseModel, Field, EmailStr
from typing import List, Optional, Literal
from datetime import datetime, timezone, timedelta

import bcrypt
import jwt

from emergentintegrations.llm.chat import LlmChat, UserMessage


ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

# --- DB ---
mongo_url = os.environ["MONGO_URL"]
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ["DB_NAME"]]

# --- Config ---
JWT_SECRET = os.environ["JWT_SECRET"]
JWT_ALG = "HS256"
JWT_EXP_DAYS = 30
EMERGENT_LLM_KEY = os.environ["EMERGENT_LLM_KEY"]

app = FastAPI(title="Cook It Up API")
api_router = APIRouter(prefix="/api")
security = HTTPBearer()


# =====================================================
# MODELS
# =====================================================
def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class UserRegister(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)
    name: str = Field(min_length=1, max_length=80)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class ProfileUpdate(BaseModel):
    age: Optional[int] = Field(default=None, ge=5, le=120)
    gender: Optional[Literal["masculin", "feminin", "altul"]] = None
    weight_kg: Optional[float] = Field(default=None, ge=20, le=300)
    height_cm: Optional[float] = Field(default=None, ge=80, le=250)
    diet: Optional[Literal["normal", "vegetarian", "vegan", "fara_gluten", "fara_lactoza"]] = "normal"
    goal: Optional[Literal["echilibrat", "slabire", "masa_musculara", "energie"]] = "echilibrat"


class UserPublic(BaseModel):
    id: str
    email: EmailStr
    name: str
    profile: ProfileUpdate = Field(default_factory=ProfileUpdate)
    created_at: str


class GenerateRecipesRequest(BaseModel):
    ingredients: List[str] = Field(min_length=1)
    craving: Optional[str] = None  # e.g. "ceva dulce", "sățios"
    max_time_minutes: Optional[int] = Field(default=None, ge=5, le=240)


class RecipeIngredient(BaseModel):
    name: str
    quantity: Optional[str] = None
    have_at_home: bool = True


class Recipe(BaseModel):
    id: str
    title: str
    description: str
    image_url: str
    match_percentage: int
    cooking_time_minutes: int
    difficulty: str
    servings: int
    calories_per_serving: int
    ingredients_used: List[str]
    ingredients_extra: List[str]
    steps: List[str]
    tags: List[str]
    nutrition_note: Optional[str] = None


class GenerateRecipesResponse(BaseModel):
    generation_id: str
    recipes: List[Recipe]


# =====================================================
# AUTH HELPERS
# =====================================================
def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(pw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False


def create_token(user_id: str) -> str:
    payload = {
        "sub": user_id,
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(days=JWT_EXP_DAYS),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALG)


async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)) -> dict:
    token = credentials.credentials
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALG])
        user_id = payload.get("sub")
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Token invalid")
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not user:
        raise HTTPException(status_code=401, detail="Utilizator inexistent")
    return user


def user_to_public(u: dict) -> UserPublic:
    return UserPublic(
        id=u["id"],
        email=u["email"],
        name=u["name"],
        profile=ProfileUpdate(**(u.get("profile") or {})),
        created_at=u.get("created_at", now_iso()),
    )


# =====================================================
# AUTH ROUTES
# =====================================================
@api_router.post("/auth/register")
async def register(body: UserRegister):
    existing = await db.users.find_one({"email": body.email.lower()})
    if existing:
        raise HTTPException(status_code=400, detail="Acest email este deja folosit")
    user = {
        "id": str(uuid.uuid4()),
        "email": body.email.lower(),
        "password_hash": hash_password(body.password),
        "name": body.name,
        "profile": ProfileUpdate().model_dump(),
        "created_at": now_iso(),
    }
    await db.users.insert_one(user)
    token = create_token(user["id"])
    return {"token": token, "user": user_to_public(user).model_dump()}


@api_router.post("/auth/login")
async def login(body: UserLogin):
    user = await db.users.find_one({"email": body.email.lower()}, {"_id": 0})
    if not user or not verify_password(body.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Email sau parolă greșită")
    token = create_token(user["id"])
    return {"token": token, "user": user_to_public(user).model_dump()}


@api_router.get("/auth/me")
async def me(user: dict = Depends(get_current_user)):
    return user_to_public(user).model_dump()


@api_router.put("/profile")
async def update_profile(body: ProfileUpdate, user: dict = Depends(get_current_user)):
    current = ProfileUpdate(**(user.get("profile") or {})).model_dump()
    incoming = body.model_dump(exclude_none=True)
    current.update(incoming)
    await db.users.update_one({"id": user["id"]}, {"$set": {"profile": current}})
    user["profile"] = current
    return user_to_public(user).model_dump()


# =====================================================
# RECIPE GENERATION
# =====================================================
def _build_image_url(query: str) -> str:
    q = urllib.parse.quote(f"{query}, food photography, top view, vibrant, appetizing")
    seed = uuid.uuid4().hex[:8]
    return f"https://image.pollinations.ai/prompt/{q}?width=720&height=480&nologo=true&seed={seed}"


def _build_profile_context(profile: dict) -> str:
    if not profile:
        return "Fără informații de profil."
    parts = []
    if profile.get("age"):
        parts.append(f"vârstă {profile['age']} ani")
    if profile.get("gender"):
        parts.append(f"gen {profile['gender']}")
    if profile.get("weight_kg"):
        parts.append(f"greutate {profile['weight_kg']} kg")
    if profile.get("height_cm"):
        parts.append(f"înălțime {profile['height_cm']} cm")
    if profile.get("diet"):
        parts.append(f"dietă {profile['diet']}")
    if profile.get("goal"):
        parts.append(f"obiectiv {profile['goal']}")
    return ", ".join(parts) if parts else "Fără informații de profil."


async def _favorite_tags(user_id: str) -> List[str]:
    favs = await db.recipes.find({"user_id": user_id, "is_favorite": True}, {"_id": 0, "tags": 1}).to_list(50)
    tags: List[str] = []
    for f in favs:
        tags.extend(f.get("tags", []))
    # dedupe keep order
    seen = set()
    out = []
    for t in tags:
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out[:10]


async def _generate_recipes_with_ai(
    ingredients: List[str],
    profile: dict,
    favorite_tags: List[str],
    craving: Optional[str],
    max_time: Optional[int],
) -> List[dict]:
    system = (
        "Ești un chef român creativ și prietenos care creează rețete potrivite folosind doar ingredientele "
        "disponibile. Răspunzi STRICT în JSON valid, fără text suplimentar, fără markdown."
    )
    fav_part = f"Preferințe anterioare (taguri rețete favorite): {', '.join(favorite_tags)}." if favorite_tags else ""
    craving_part = f"Utilizatorul are poftă de: {craving}." if craving else ""
    time_part = f"Timp maxim de gătit: {max_time} minute." if max_time else ""

    prompt = f"""
Generează exact 3 rețete diferite în limba ROMÂNĂ folosind în principal aceste ingrediente: {', '.join(ingredients)}.

Profil utilizator: {_build_profile_context(profile)}
{fav_part}
{craving_part}
{time_part}

Reguli importante:
- Foloseste în principal ingredientele de mai sus. Poți adăuga maxim 3-4 ingrediente comune din cămară (sare, piper, ulei, condimente, apă).
- Adaptează caloriile, porțiile și sugestiile la profilul utilizatorului.
- Pașii trebuie să fie clari, numerotați logic și foarte detaliați (minim 5 pași).
- Toate textele în română.

Răspunde STRICT cu acest JSON (fără ``` și fără explicații):
{{
  "recipes": [
    {{
      "title": "Titlu apetisant",
      "description": "Descriere scurtă, 1-2 propoziții",
      "match_percentage": 92,
      "cooking_time_minutes": 25,
      "difficulty": "ușor | mediu | avansat",
      "servings": 2,
      "calories_per_serving": 420,
      "ingredients_used": ["lista ingredientelor disponibile folosite"],
      "ingredients_extra": ["ingrediente comune adăugate"],
      "steps": ["Pasul 1...", "Pasul 2...", "..."],
      "tags": ["rapid", "sățios", "vegetarian"],
      "nutrition_note": "Notă scurtă nutrițională adaptată profilului",
      "image_query": "scurt prompt EN pentru imaginea preparatului, ex: 'creamy mushroom pasta on white plate'"
    }}
  ]
}}
"""

    chat = LlmChat(
        api_key=EMERGENT_LLM_KEY,
        session_id=f"recipes-{uuid.uuid4()}",
        system_message=system,
    ).with_model("anthropic", "claude-sonnet-4-5-20250929")

    msg = UserMessage(text=prompt)
    response = await chat.send_message(msg)

    text = response if isinstance(response, str) else str(response)
    # try direct json
    try:
        data = json.loads(text)
    except Exception:
        # try extract first {...}
        m = re.search(r"\{[\s\S]*\}", text)
        if not m:
            raise HTTPException(status_code=500, detail="AI nu a returnat JSON valid")
        data = json.loads(m.group(0))

    recipes = data.get("recipes", [])
    if not recipes:
        raise HTTPException(status_code=500, detail="Nu am putut genera rețete")
    return recipes


@api_router.post("/recipes/generate", response_model=GenerateRecipesResponse)
async def generate_recipes(body: GenerateRecipesRequest, user: dict = Depends(get_current_user)):
    profile = user.get("profile") or {}
    fav_tags = await _favorite_tags(user["id"])
    raw_recipes = await _generate_recipes_with_ai(
        body.ingredients, profile, fav_tags, body.craving, body.max_time_minutes
    )

    gen_id = str(uuid.uuid4())
    user_ingredients_lower = {i.strip().lower() for i in body.ingredients}
    out: List[Recipe] = []
    for r in raw_recipes[:3]:
        try:
            image_query = r.get("image_query") or r.get("title", "delicious food")
            used = r.get("ingredients_used") or []
            # auto-compute match if missing
            match = r.get("match_percentage")
            if not isinstance(match, int):
                hits = sum(1 for u in used if u.strip().lower() in user_ingredients_lower)
                total = max(len(used), 1)
                match = int(round(hits * 100 / total))

            recipe = Recipe(
                id=str(uuid.uuid4()),
                title=r.get("title", "Rețetă"),
                description=r.get("description", ""),
                image_url=_build_image_url(image_query),
                match_percentage=int(min(max(match, 0), 100)),
                cooking_time_minutes=int(r.get("cooking_time_minutes") or 30),
                difficulty=r.get("difficulty") or "ușor",
                servings=int(r.get("servings") or 2),
                calories_per_serving=int(r.get("calories_per_serving") or 400),
                ingredients_used=used,
                ingredients_extra=r.get("ingredients_extra") or [],
                steps=r.get("steps") or [],
                tags=r.get("tags") or [],
                nutrition_note=r.get("nutrition_note"),
            )
            out.append(recipe)

            # persist
            doc = recipe.model_dump()
            doc.update(
                {
                    "user_id": user["id"],
                    "generation_id": gen_id,
                    "input_ingredients": body.ingredients,
                    "craving": body.craving,
                    "is_favorite": False,
                    "created_at": now_iso(),
                }
            )
            await db.recipes.insert_one(doc)
        except Exception as e:
            logging.exception("Failed to parse a recipe: %s", e)
            continue

    if not out:
        raise HTTPException(status_code=500, detail="Nu am putut genera rețete valide")

    # log generation
    await db.generations.insert_one(
        {
            "id": gen_id,
            "user_id": user["id"],
            "ingredients": body.ingredients,
            "craving": body.craving,
            "created_at": now_iso(),
            "recipe_ids": [r.id for r in out],
        }
    )

    return GenerateRecipesResponse(generation_id=gen_id, recipes=out)


@api_router.get("/recipes/{recipe_id}")
async def get_recipe(recipe_id: str, user: dict = Depends(get_current_user)):
    doc = await db.recipes.find_one({"id": recipe_id, "user_id": user["id"]}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="Rețeta nu a fost găsită")
    return doc


@api_router.post("/recipes/{recipe_id}/favorite")
async def toggle_favorite(recipe_id: str, user: dict = Depends(get_current_user)):
    doc = await db.recipes.find_one({"id": recipe_id, "user_id": user["id"]}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="Rețeta nu a fost găsită")
    new_val = not bool(doc.get("is_favorite"))
    await db.recipes.update_one({"id": recipe_id, "user_id": user["id"]}, {"$set": {"is_favorite": new_val}})
    return {"id": recipe_id, "is_favorite": new_val}


@api_router.get("/recipes/favorites/list")
async def list_favorites(user: dict = Depends(get_current_user)):
    docs = await db.recipes.find(
        {"user_id": user["id"], "is_favorite": True}, {"_id": 0}
    ).sort("created_at", -1).to_list(200)
    return docs


@api_router.get("/recipes/history/list")
async def list_history(user: dict = Depends(get_current_user)):
    docs = await db.generations.find({"user_id": user["id"]}, {"_id": 0}).sort("created_at", -1).to_list(50)
    # attach a preview of recipe titles
    for g in docs:
        rids = g.get("recipe_ids", [])
        recipes = await db.recipes.find(
            {"id": {"$in": rids}, "user_id": user["id"]},
            {"_id": 0, "id": 1, "title": 1, "image_url": 1, "match_percentage": 1, "cooking_time_minutes": 1},
        ).to_list(10)
        g["recipes"] = recipes
    return docs


@api_router.get("/")
async def root():
    return {"status": "ok", "app": "Cook It Up"}


# include router
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
