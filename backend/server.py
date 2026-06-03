from fastapi import FastAPI, APIRouter, HTTPException, Depends, Response, Header, Query, BackgroundTasks
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import RedirectResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import json
import logging
import uuid
import re
import secrets
import asyncio
import urllib.parse
from pathlib import Path
from pydantic import BaseModel, Field, EmailStr
from typing import List, Optional, Literal
from datetime import datetime, timezone, timedelta

import bcrypt
import jwt
import requests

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
APP_NAME = "cookitup"
STORAGE_URL = "https://integrations.emergentagent.com/objstore/api/v1/storage"

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

app = FastAPI(title="Cook It Up API")
api_router = APIRouter(prefix="/api")
security = HTTPBearer()

# --- Storage state ---
_storage_key: Optional[str] = None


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
    onboarded: bool = False
    created_at: str


class GenerateRecipesRequest(BaseModel):
    ingredients: List[str] = Field(min_length=1)
    craving: Optional[str] = None
    max_time_minutes: Optional[int] = Field(default=None, ge=5, le=240)


class Recipe(BaseModel):
    id: str
    title: str
    description: str
    image_url: str
    image_fallback_url: Optional[str] = None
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


class BulkRecipeIds(BaseModel):
    recipe_ids: List[str] = Field(min_length=1)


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


def _profile_complete(profile: dict) -> bool:
    if not profile:
        return False
    return all(profile.get(k) is not None for k in ("age", "gender", "weight_kg", "height_cm"))


def user_to_public(u: dict) -> UserPublic:
    profile = u.get("profile") or {}
    return UserPublic(
        id=u["id"],
        email=u["email"],
        name=u["name"],
        profile=ProfileUpdate(**profile),
        onboarded=bool(u.get("onboarded")) or _profile_complete(profile),
        created_at=u.get("created_at", now_iso()),
    )


# =====================================================
# OBJECT STORAGE
# =====================================================
def init_storage() -> Optional[str]:
    global _storage_key
    if _storage_key:
        return _storage_key
    try:
        resp = requests.post(f"{STORAGE_URL}/init", json={"emergent_key": EMERGENT_LLM_KEY}, timeout=30)
        resp.raise_for_status()
        _storage_key = resp.json()["storage_key"]
        logger.info("Object storage initialized")
        return _storage_key
    except Exception as e:
        logger.error("Storage init failed: %s", e)
        return None


def storage_put(path: str, data: bytes, content_type: str) -> Optional[dict]:
    key = init_storage()
    if not key:
        return None
    try:
        resp = requests.put(
            f"{STORAGE_URL}/objects/{path}",
            headers={"X-Storage-Key": key, "Content-Type": content_type},
            data=data,
            timeout=60,
        )
        if resp.status_code == 403:
            # key expired, re-init once
            global _storage_key
            _storage_key = None
            key = init_storage()
            if not key:
                return None
            resp = requests.put(
                f"{STORAGE_URL}/objects/{path}",
                headers={"X-Storage-Key": key, "Content-Type": content_type},
                data=data,
                timeout=60,
            )
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        logger.warning("Storage put failed for %s: %s", path, e)
        return None


def storage_get(path: str) -> Optional[tuple]:
    key = init_storage()
    if not key:
        return None
    try:
        resp = requests.get(f"{STORAGE_URL}/objects/{path}", headers={"X-Storage-Key": key}, timeout=30)
        if resp.status_code == 403:
            global _storage_key
            _storage_key = None
            key = init_storage()
            if not key:
                return None
            resp = requests.get(f"{STORAGE_URL}/objects/{path}", headers={"X-Storage-Key": key}, timeout=30)
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        return resp.content, resp.headers.get("Content-Type", "image/jpeg")
    except Exception as e:
        logger.warning("Storage get failed for %s: %s", path, e)
        return None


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
        "onboarded": False,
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
    onboarded = bool(user.get("onboarded")) or _profile_complete(current)
    await db.users.update_one(
        {"id": user["id"]},
        {"$set": {"profile": current, "onboarded": onboarded}},
    )
    user["profile"] = current
    user["onboarded"] = onboarded
    return user_to_public(user).model_dump()


# =====================================================
# IMAGE GENERATION / STORAGE
# =====================================================
_FALLBACK_FOOD_IMAGES = [
    "https://images.unsplash.com/photo-1546069901-ba9599a7e63c?w=720&q=70",
    "https://images.unsplash.com/photo-1565299624946-b28f40a0ae38?w=720&q=70",
    "https://images.unsplash.com/photo-1567620905732-2d1ec7ab7445?w=720&q=70",
    "https://images.unsplash.com/photo-1490645935967-10de6ba17061?w=720&q=70",
    "https://images.unsplash.com/photo-1555939594-58d7cb561ad1?w=720&q=70",
    "https://images.unsplash.com/photo-1540189549336-e6e99c3679fe?w=720&q=70",
    "https://images.unsplash.com/photo-1551183053-bf91a1d81141?w=720&q=70",
    "https://images.unsplash.com/photo-1565958011703-44f9829ba187?w=720&q=70",
    "https://images.unsplash.com/photo-1473093295043-cdd812d0e601?w=720&q=70",
    "https://images.unsplash.com/photo-1574484284002-952d92456975?w=720&q=70",
    "https://images.unsplash.com/photo-1504674900247-0877df9cc836?w=720&q=70",
    "https://images.unsplash.com/photo-1432139509613-5c4255815697?w=720&q=70",
    "https://images.unsplash.com/photo-1484723091739-30a097e8f929?w=720&q=70",
    "https://images.unsplash.com/photo-1546549032-9571cd6b27df?w=720&q=70",
    "https://images.unsplash.com/photo-1512621776951-a57141f2eefd?w=720&q=70",
    "https://images.unsplash.com/photo-1495521821757-a1efb6729352?w=720&q=70",
    "https://images.unsplash.com/photo-1476224203421-9ac39bcb3327?w=720&q=70",
    "https://images.unsplash.com/photo-1559847844-5315695dadae?w=720&q=70",
    "https://images.unsplash.com/photo-1563379091339-03b21ab4a4f8?w=720&q=70",
    "https://images.unsplash.com/photo-1482049016688-2d3e1b311543?w=720&q=70",
]


def _pollinations_url(query: str, recipe_uuid: str) -> str:
    q = urllib.parse.quote(f"{query}, food photography, top view, vibrant, appetizing")
    seed = int(recipe_uuid.replace("-", "")[:8], 16) % 100000
    return f"https://image.pollinations.ai/prompt/{q}?width=720&height=480&nologo=true&seed={seed}"


def _unsplash_fallback(recipe_uuid: str) -> str:
    idx = int(recipe_uuid.replace("-", "")[:6], 16) % len(_FALLBACK_FOOD_IMAGES)
    return _FALLBACK_FOOD_IMAGES[idx]


def _download_image(url: str, timeout: int = 25) -> Optional[bytes]:
    try:
        r = requests.get(url, timeout=timeout, headers={"User-Agent": "CookItUp/1.0"})
        if r.status_code == 200 and r.content and len(r.content) > 1000:
            return r.content
    except Exception as e:
        logger.warning("Image download failed (%s): %s", url, e)
    return None


def _persist_recipe_image(recipe_id: str, query: str) -> str:
    """Download from pollinations (or fallback) and save to object storage. Returns canonical image_url path."""
    storage_path = f"{APP_NAME}/recipes/{recipe_id}.jpg"
    # try pollinations first
    data = _download_image(_pollinations_url(query, recipe_id), timeout=30)
    if not data:
        # try unsplash fallback
        data = _download_image(_unsplash_fallback(recipe_id), timeout=15)
    if data:
        result = storage_put(storage_path, data, "image/jpeg")
        if result:
            return storage_path
    return ""


async def _persist_recipe_image_async(recipe_id: str, query: str) -> str:
    return await asyncio.to_thread(_persist_recipe_image, recipe_id, query)


async def _persist_and_update_recipe_image(recipe_id: str, query: str) -> None:
    """Background task: persist image and update the recipe doc's storage_path."""
    try:
        stored = await asyncio.to_thread(_persist_recipe_image, recipe_id, query)
        if stored:
            await db.recipes.update_one({"id": recipe_id}, {"$set": {"image_storage_path": stored}})
        else:
            logger.warning("Image persistence failed for recipe %s (no storage path)", recipe_id)
    except Exception as e:
        logger.exception("Background image persistence error for %s: %s", recipe_id, e)


# =====================================================
# RECIPE GENERATION
# =====================================================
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
    """Collect tags from this user's favorite recipes (via user_favorites join)."""
    favs = await db.user_favorites.find({"user_id": user_id}, {"_id": 0, "recipe_id": 1}).to_list(50)
    rids = [f["recipe_id"] for f in favs]
    if not rids:
        return []
    recipes = await db.recipes.find({"id": {"$in": rids}}, {"_id": 0, "tags": 1}).to_list(50)
    tags: List[str] = []
    for r in recipes:
        tags.extend(r.get("tags", []))
    seen, out = set(), []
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
- Adaptează caloriile, porțiile și sugestiile la profilul utilizatorului (vârstă, gen, greutate, înălțime, dietă, obiectiv).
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
    try:
        data = json.loads(text)
    except Exception:
        m = re.search(r"\{[\s\S]*\}", text)
        if not m:
            raise HTTPException(status_code=500, detail="AI nu a returnat JSON valid")
        data = json.loads(m.group(0))

    recipes = data.get("recipes", [])
    if not recipes:
        raise HTTPException(status_code=500, detail="Nu am putut genera rețete")
    return recipes


def _recipe_image_url(recipe_id: str) -> str:
    """Frontend always hits our endpoint; we resolve internally (storage hit OR redirect to pollinations)."""
    return f"/api/files/recipes/{recipe_id}.jpg"


@api_router.post("/recipes/generate", response_model=GenerateRecipesResponse)
async def generate_recipes(
    body: GenerateRecipesRequest,
    background_tasks: BackgroundTasks,
    user: dict = Depends(get_current_user),
):
    if not user.get("onboarded"):
        raise HTTPException(status_code=403, detail="Completează-ți profilul mai întâi")

    profile = user.get("profile") or {}
    fav_tags = await _favorite_tags(user["id"])
    raw_recipes = await _generate_recipes_with_ai(
        body.ingredients, profile, fav_tags, body.craving, body.max_time_minutes
    )

    gen_id = str(uuid.uuid4())
    user_ingredients_lower = {i.strip().lower() for i in body.ingredients}

    out: List[Recipe] = []
    for r in raw_recipes[:3]:
        image_query = r.get("image_query") or r.get("title", "delicious food")
        used = r.get("ingredients_used") or []
        match = r.get("match_percentage")
        if not isinstance(match, int):
            hits = sum(1 for u in used if u.strip().lower() in user_ingredients_lower)
            total = max(len(used), 1)
            match = int(round(hits * 100 / total))
        rid = str(uuid.uuid4())

        recipe_doc = {
            "id": rid,
            "title": r.get("title", "Rețetă"),
            "description": r.get("description", ""),
            "image_url": _recipe_image_url(rid),
            "image_fallback_url": _unsplash_fallback(rid),
            "image_storage_path": None,
            "image_query": image_query,
            "match_percentage": int(min(max(match, 0), 100)),
            "cooking_time_minutes": int(r.get("cooking_time_minutes") or 30),
            "difficulty": r.get("difficulty") or "ușor",
            "servings": int(r.get("servings") or 2),
            "calories_per_serving": int(r.get("calories_per_serving") or 400),
            "ingredients_used": used,
            "ingredients_extra": r.get("ingredients_extra") or [],
            "steps": r.get("steps") or [],
            "tags": r.get("tags") or [],
            "nutrition_note": r.get("nutrition_note"),
            "created_by_user_id": user["id"],
            "created_at": now_iso(),
            "share_token": None,
            "share_enabled": False,
        }
        await db.recipes.insert_one(recipe_doc)
        out.append(Recipe(**{k: recipe_doc[k] for k in Recipe.model_fields.keys() if k in recipe_doc}))

        # Schedule image persistence in background — DON'T block response
        background_tasks.add_task(_persist_and_update_recipe_image, rid, image_query)

    if not out:
        raise HTTPException(status_code=500, detail="Nu am putut genera rețete valide")

    await db.generations.insert_one({
        "id": gen_id,
        "user_id": user["id"],
        "ingredients": body.ingredients,
        "craving": body.craving,
        "created_at": now_iso(),
        "recipe_ids": [r.id for r in out],
    })
    return GenerateRecipesResponse(generation_id=gen_id, recipes=out)


# --- recipe image endpoint (public, image bytes from storage; redirect to live source while pending) ---
@app.get("/api/files/recipes/{recipe_id}.jpg")
async def get_recipe_image(recipe_id: str):
    doc = await db.recipes.find_one(
        {"id": recipe_id},
        {"_id": 0, "image_storage_path": 1, "image_query": 1, "title": 1, "image_fallback_url": 1},
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Not found")
    path = doc.get("image_storage_path")
    if path:
        got = await asyncio.to_thread(storage_get, path)
        if got:
            content, ctype = got
            return Response(
                content=content,
                media_type=ctype or "image/jpeg",
                headers={"Cache-Control": "public, max-age=31536000, immutable"},
            )
    # Storage not ready yet (background task pending) or upload failed.
    # Redirect to pollinations.ai (live, deterministic per recipe). Frontend onError still falls back to image_fallback_url.
    query = doc.get("image_query") or doc.get("title") or "food"
    return RedirectResponse(url=_pollinations_url(query, recipe_id), status_code=302)


# =====================================================
# RECIPE ACCESS (history + favorites + share)
# =====================================================
async def _user_can_access_recipe(user_id: str, recipe_id: str) -> bool:
    """A user can see a recipe if: they generated it, they favorited it, or it's been shared."""
    in_gen = await db.generations.find_one({"user_id": user_id, "recipe_ids": recipe_id})
    if in_gen:
        return True
    fav = await db.user_favorites.find_one({"user_id": user_id, "recipe_id": recipe_id})
    return bool(fav)


@api_router.get("/recipes/{recipe_id}")
async def get_recipe(recipe_id: str, user: dict = Depends(get_current_user)):
    doc = await db.recipes.find_one({"id": recipe_id}, {"_id": 0, "password_hash": 0} if False else {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="Rețeta nu a fost găsită")
    if not await _user_can_access_recipe(user["id"], recipe_id):
        raise HTTPException(status_code=404, detail="Rețeta nu a fost găsită")
    doc["is_favorite"] = bool(await db.user_favorites.find_one({"user_id": user["id"], "recipe_id": recipe_id}))
    return doc


@api_router.post("/recipes/{recipe_id}/favorite")
async def toggle_favorite(recipe_id: str, user: dict = Depends(get_current_user)):
    recipe = await db.recipes.find_one({"id": recipe_id}, {"_id": 0, "id": 1})
    if not recipe:
        raise HTTPException(status_code=404, detail="Rețeta nu a fost găsită")
    existing = await db.user_favorites.find_one({"user_id": user["id"], "recipe_id": recipe_id})
    if existing:
        await db.user_favorites.delete_one({"user_id": user["id"], "recipe_id": recipe_id})
        return {"id": recipe_id, "is_favorite": False}
    await db.user_favorites.insert_one({
        "user_id": user["id"],
        "recipe_id": recipe_id,
        "added_at": now_iso(),
    })
    return {"id": recipe_id, "is_favorite": True}


@api_router.get("/recipes/favorites/list")
async def list_favorites(user: dict = Depends(get_current_user)):
    favs = await db.user_favorites.find({"user_id": user["id"]}, {"_id": 0}).sort("added_at", -1).to_list(500)
    rids = [f["recipe_id"] for f in favs]
    if not rids:
        return []
    recipes = await db.recipes.find({"id": {"$in": rids}}, {"_id": 0}).to_list(500)
    by_id = {r["id"]: r for r in recipes}
    # preserve favorite order (most recent first)
    ordered = []
    for f in favs:
        r = by_id.get(f["recipe_id"])
        if r:
            r["added_at"] = f.get("added_at")
            r["is_favorite"] = True
            ordered.append(r)
    return ordered


@api_router.post("/recipes/favorites/bulk-delete")
async def bulk_delete_favorites(body: BulkRecipeIds, user: dict = Depends(get_current_user)):
    result = await db.user_favorites.delete_many({
        "user_id": user["id"],
        "recipe_id": {"$in": body.recipe_ids},
    })
    return {"deleted": result.deleted_count}


@api_router.get("/recipes/history/list")
async def list_history(user: dict = Depends(get_current_user)):
    docs = await db.generations.find({"user_id": user["id"]}, {"_id": 0}).sort("created_at", -1).to_list(50)
    for g in docs:
        rids = g.get("recipe_ids", [])
        recipes = await db.recipes.find(
            {"id": {"$in": rids}},
            {"_id": 0, "id": 1, "title": 1, "image_url": 1, "image_fallback_url": 1, "match_percentage": 1, "cooking_time_minutes": 1},
        ).to_list(10)
        # preserve original order
        by_id = {r["id"]: r for r in recipes}
        g["recipes"] = [by_id[r] for r in rids if r in by_id]
    return docs


# --- Share ---
@api_router.post("/recipes/{recipe_id}/share")
async def enable_share(recipe_id: str, user: dict = Depends(get_current_user)):
    recipe = await db.recipes.find_one({"id": recipe_id}, {"_id": 0})
    if not recipe:
        raise HTTPException(status_code=404, detail="Rețeta nu a fost găsită")
    if not await _user_can_access_recipe(user["id"], recipe_id):
        raise HTTPException(status_code=403, detail="Nu poți partaja această rețetă")
    token = recipe.get("share_token")
    if not token:
        token = secrets.token_urlsafe(10)
        await db.recipes.update_one(
            {"id": recipe_id},
            {"$set": {"share_token": token, "share_enabled": True}},
        )
    elif not recipe.get("share_enabled"):
        await db.recipes.update_one({"id": recipe_id}, {"$set": {"share_enabled": True}})
    return {"share_token": token, "share_enabled": True}


@api_router.get("/public/recipes/{share_token}")
async def public_recipe(share_token: str):
    doc = await db.recipes.find_one(
        {"share_token": share_token, "share_enabled": True},
        {"_id": 0, "created_by_user_id": 0},
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Rețeta nu a fost găsită sau nu mai e publică")
    return doc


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


@app.on_event("startup")
async def startup_event():
    # Init storage
    await asyncio.to_thread(init_storage)
    # Migrate legacy recipes: move per-user is_favorite=True to user_favorites collection,
    # and ensure image_fallback_url is populated.
    try:
        async for doc in db.recipes.find({}, {"_id": 0, "id": 1, "user_id": 1, "is_favorite": 1, "image_fallback_url": 1, "title": 1, "created_by_user_id": 1}):
            rid = doc.get("id")
            if not rid:
                continue
            updates = {}
            # set created_by from old user_id
            if not doc.get("created_by_user_id") and doc.get("user_id"):
                updates["created_by_user_id"] = doc["user_id"]
            # ensure fallback
            if not doc.get("image_fallback_url") or "loremflickr" in str(doc.get("image_fallback_url", "")):
                updates["image_fallback_url"] = _unsplash_fallback(rid)
            if updates:
                await db.recipes.update_one({"id": rid}, {"$set": updates})
            # migrate is_favorite=True to user_favorites
            if doc.get("is_favorite") and doc.get("user_id"):
                exists = await db.user_favorites.find_one({"user_id": doc["user_id"], "recipe_id": rid})
                if not exists:
                    await db.user_favorites.insert_one({
                        "user_id": doc["user_id"],
                        "recipe_id": rid,
                        "added_at": doc.get("created_at", now_iso()),
                    })
        # clean up is_favorite / user_id leftover fields on recipes (keep created_by_user_id only)
        await db.recipes.update_many({}, {"$unset": {"is_favorite": "", "user_id": "", "generation_id": "", "input_ingredients": "", "craving": ""}})
        # ensure all users have onboarded field
        await db.users.update_many({"onboarded": {"$exists": False}}, {"$set": {"onboarded": False}})
        logger.info("Startup migrations done")
    except Exception as e:
        logger.warning("Startup migration warning: %s", e)


@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
