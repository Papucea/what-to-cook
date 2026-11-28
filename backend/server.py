from fastapi import FastAPI, APIRouter, HTTPException, Depends, Response, Header, Query, BackgroundTasks, Request
from fastapi.responses import HTMLResponse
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


# =====================================================
# GEMINI CHAT SHIM (inlocuieste emergentintegrations)
# Apelurile LlmChat / UserMessage / ImageContent din restul fisierului
# raman neschimbate, dar merg prin API-ul Google Gemini cu cheia ta
# (variabila de mediu GEMINI_API_KEY).
# =====================================================
GEMINI_MODELS = [
    m.strip()
    for m in os.environ.get(
        "GEMINI_MODELS", "gemini-3.5-flash-lite,gemini-3.1-flash-lite,gemini-3.5-flash"
    ).split(",")
    if m.strip()
]


class ChatError(Exception):
    pass


def _guess_mime(b64: str) -> str:
    if b64.startswith("iVBOR"):
        return "image/png"
    if b64.startswith("UklGR"):
        return "image/webp"
    if b64.startswith("R0lGOD"):
        return "image/gif"
    return "image/jpeg"


class ImageContent:
    def __init__(self, image_base64: str):
        self.image_base64 = image_base64
        self.mime_type = _guess_mime(image_base64)


class UserMessage:
    def __init__(self, text: str, file_contents=None):
        self.text = text
        self.file_contents = file_contents or []


class LlmChat:
    def __init__(self, api_key=None, session_id=None, system_message=""):
        self.system_message = system_message or ""

    def with_model(self, *args, **kwargs):
        # modelul real se alege din GEMINI_MODELS
        return self

    async def send_message(self, msg):
        return await asyncio.to_thread(self._send_sync, msg)

    def _send_sync(self, msg) -> str:
        log = logging.getLogger("gemini")
        key = os.environ.get("GEMINI_API_KEY", "")
        if not key:
            raise ChatError("Lipseste variabila GEMINI_API_KEY")

        parts = [{"text": msg.text}]
        for f in msg.file_contents:
            parts.append({"inline_data": {"mime_type": f.mime_type, "data": f.image_base64}})
        body = {
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"temperature": 0.8, "maxOutputTokens": 8192},
        }
        if self.system_message:
            body["system_instruction"] = {"parts": [{"text": self.system_message}]}

        last_err = "nicio incercare"
        for model in GEMINI_MODELS:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            try:
                resp = requests.post(
                    url,
                    headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                    json=body,
                    timeout=90,
                )
            except requests.RequestException as e:
                last_err = f"{model}: {e}"
                log.warning("Gemini request failed: %s", last_err)
                continue

            if resp.status_code == 200:
                data = resp.json()
                cands = data.get("candidates") or []
                texts = []
                if cands:
                    for p in (cands[0].get("content") or {}).get("parts") or []:
                        if p.get("text") and not p.get("thought"):
                            texts.append(p["text"])
                text = "".join(texts).strip()
                if text:
                    return text
                last_err = f"{model}: raspuns gol"
                log.warning("Gemini empty response: %s", last_err)
                continue

            last_err = f"{model}: HTTP {resp.status_code} {resp.text[:300]}"
            log.warning("Gemini error: %s", last_err)
            if resp.status_code in (400, 401, 403):
                break  # cheie invalida / acces refuzat: alt model nu ajuta
        raise ChatError(f"Gemini a esuat: {last_err}")

from io import BytesIO
from PIL import Image, ImageDraw, ImageFont
import base64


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
EMERGENT_LLM_KEY = os.environ.get("EMERGENT_LLM_KEY", "")  # folosita doar pentru object storage (optional)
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


_IMAGE_URL_CACHE: dict = {}


def _pexels_image_url(query: str, recipe_id: str) -> Optional[str]:
    """Cauta o poza reala care se potriveste cu reteta pe Pexels (necesita PEXELS_API_KEY)."""
    key = os.environ.get("PEXELS_API_KEY", "")
    if not key or not query:
        return None
    words = query.split()
    attempts = [query]
    if len(words) > 3:
        attempts.append(" ".join(words[:3]))
    for q in attempts:
        try:
            r = requests.get(
                "https://api.pexels.com/v1/search",
                params={"query": q, "per_page": 8, "orientation": "landscape"},
                headers={"Authorization": key},
                timeout=10,
            )
            if r.status_code != 200:
                logger.warning("Pexels HTTP %s: %s", r.status_code, r.text[:200])
                continue
            photos = r.json().get("photos") or []
            if photos:
                pick = photos[int(uuid.UUID(recipe_id).int % len(photos))] if _is_uuid(recipe_id) else photos[0]
                src = pick.get("src") or {}
                url = src.get("large") or src.get("medium") or src.get("original")
                if url:
                    return url
        except Exception as e:
            logger.warning("Pexels lookup failed: %s", e)
    return None


def _is_uuid(value: str) -> bool:
    try:
        uuid.UUID(str(value))
        return True
    except Exception:
        return False


def _find_food_image_url(query: str, recipe_id: str) -> str:
    """Poza potrivita de pe Pexels, iar daca nu exista cheie / nu gaseste nimic, o poza generica de mancare."""
    cached = _IMAGE_URL_CACHE.get(recipe_id)
    if cached:
        return cached
    url = _pexels_image_url(query, recipe_id) or _unsplash_fallback(recipe_id)
    if len(_IMAGE_URL_CACHE) > 2000:
        _IMAGE_URL_CACHE.clear()
    _IMAGE_URL_CACHE[recipe_id] = url
    return url


def _persist_recipe_image(recipe_id: str, query: str) -> str:
    """Download a matching food photo (Pexels, or generic fallback) and save to object storage. Returns canonical image_url path."""
    storage_path = f"{APP_NAME}/recipes/{recipe_id}.jpg"
    data = _download_image(_find_food_image_url(query, recipe_id), timeout=20)
    if not data:
        # generic fallback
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
    # update streak + stats
    await _update_user_streak_and_stats(user["id"])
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
    # Redirect to a matching food photo (Pexels) or a generic one. Frontend onError still falls back to image_fallback_url.
    query = doc.get("image_query") or doc.get("title") or "food"
    url = await asyncio.to_thread(_find_food_image_url, query, recipe_id)
    return RedirectResponse(url=url, status_code=302)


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


# =====================================================
# STREAK / BADGES / STATS
# =====================================================
BADGE_DEFS = [
    {"id": "first_recipe", "name": "Prima rețetă", "icon": "🌟", "threshold": 1, "kind": "generations"},
    {"id": "five_recipes", "name": "Bucătar entuziast", "icon": "🥄", "threshold": 5, "kind": "generations"},
    {"id": "ten_recipes", "name": "Chef de cartier", "icon": "👨‍🍳", "threshold": 10, "kind": "generations"},
    {"id": "fifty_recipes", "name": "Chef stelat", "icon": "🌠", "threshold": 50, "kind": "generations"},
    {"id": "first_favorite", "name": "Primul favorit", "icon": "❤️", "threshold": 1, "kind": "favorites"},
    {"id": "ten_favorites", "name": "Colecționar", "icon": "📚", "threshold": 10, "kind": "favorites"},
    {"id": "streak_3", "name": "Foc mic", "icon": "🔥", "threshold": 3, "kind": "streak"},
    {"id": "streak_7", "name": "O săptămână!", "icon": "🔥🔥", "threshold": 7, "kind": "streak"},
    {"id": "streak_30", "name": "Pasionat de gătit", "icon": "🔥🔥🔥", "threshold": 30, "kind": "streak"},
    {"id": "first_share", "name": "Cunoscut printre prieteni", "icon": "📤", "threshold": 1, "kind": "shares"},
]


async def _update_user_streak_and_stats(user_id: str) -> dict:
    u = await db.users.find_one({"id": user_id}, {"_id": 0})
    if not u:
        return {}
    today = datetime.now(timezone.utc).date()
    last_str = u.get("last_cook_date")
    streak = int(u.get("streak_days") or 0)
    if last_str:
        try:
            last = datetime.fromisoformat(last_str).date()
            delta = (today - last).days
            if delta == 0:
                pass  # already counted today
            elif delta == 1:
                streak += 1
            else:
                streak = 1
        except Exception:
            streak = 1
    else:
        streak = 1
    total_gens = int(u.get("total_generations") or 0) + 1
    new_badges = await _check_and_award_badges(user_id, total_gens, streak)
    await db.users.update_one(
        {"id": user_id},
        {"$set": {
            "streak_days": streak,
            "last_cook_date": today.isoformat(),
            "total_generations": total_gens,
        }},
    )
    return {"streak_days": streak, "total_generations": total_gens, "new_badges": new_badges}


async def _check_and_award_badges(user_id: str, total_gens: int, streak: int) -> list:
    u = await db.users.find_one({"id": user_id}, {"_id": 0, "badges": 1})
    owned = set((u or {}).get("badges") or [])
    fav_count = await db.user_favorites.count_documents({"user_id": user_id})
    share_count = await db.recipes.count_documents({"created_by_user_id": user_id, "share_enabled": True})
    metrics = {"generations": total_gens, "favorites": fav_count, "streak": streak, "shares": share_count}
    new_badges = []
    for b in BADGE_DEFS:
        if b["id"] in owned:
            continue
        if metrics.get(b["kind"], 0) >= b["threshold"]:
            new_badges.append(b)
            owned.add(b["id"])
    if new_badges:
        await db.users.update_one({"id": user_id}, {"$set": {"badges": list(owned)}})
    return new_badges


def _level_from_gens(total: int) -> dict:
    levels = [
        (0, "Vizitator", 5),
        (5, "Bucătar de weekend", 15),
        (15, "Chef de cartier", 35),
        (35, "Chef stelat", 100),
        (100, "Master Chef", 999),
    ]
    for i, (low, name, nxt) in enumerate(levels):
        if total < nxt:
            return {
                "level": i + 1,
                "name": name,
                "progress": total - low,
                "needed_to_next": nxt - total,
                "next_milestone": nxt,
            }
    return {"level": len(levels), "name": "Master Chef", "progress": total, "needed_to_next": 0, "next_milestone": total}


@api_router.get("/me/stats")
async def my_stats(user: dict = Depends(get_current_user)):
    total_gens = int(user.get("total_generations") or 0)
    fav_count = await db.user_favorites.count_documents({"user_id": user["id"]})
    gens = await db.generations.find({"user_id": user["id"]}, {"_id": 0, "ingredients": 1, "created_at": 1}).to_list(200)
    # most-used ingredients
    from collections import Counter
    counter = Counter()
    for g in gens:
        for ing in g.get("ingredients", []) or []:
            counter[ing.lower()] += 1
    top_ings = [{"name": k, "count": v} for k, v in counter.most_common(5)]
    # weekly count (last 7 days)
    week_ago = datetime.now(timezone.utc) - timedelta(days=7)
    week_count = sum(1 for g in gens if g.get("created_at") and datetime.fromisoformat(g["created_at"]) >= week_ago)
    return {
        "streak_days": int(user.get("streak_days") or 0),
        "total_generations": total_gens,
        "favorites_count": fav_count,
        "top_ingredients": top_ings,
        "this_week": week_count,
        "level": _level_from_gens(total_gens),
        "badges": [b for b in BADGE_DEFS if b["id"] in set(user.get("badges") or [])],
        "available_badges": BADGE_DEFS,
    }


# =====================================================
# FRIDGE SCAN (vision)
# =====================================================
class ImageBase64Request(BaseModel):
    image_base64: str


@api_router.post("/ingredients/scan")
async def scan_ingredients(body: ImageBase64Request, user: dict = Depends(get_current_user)):
    raw = body.image_base64
    if "," in raw and raw.startswith("data:"):
        raw = raw.split(",", 1)[1]
    chat = LlmChat(
        api_key=EMERGENT_LLM_KEY,
        session_id=f"scan-{uuid.uuid4()}",
        system_message=(
            "Ești un asistent care identifică alimente și ingrediente într-o poză. "
            "Răspunzi STRICT în JSON valid, fără markdown, fără text suplimentar."
        ),
    ).with_model("gemini", "gemini-3-flash-preview")

    prompt = (
        "Analizează imaginea și extrage doar ingredientele/alimentele vizibile (frigider, "
        "cămară, masă, ce e). Returnează o listă în română (cuvinte simple, fără cantități, "
        "fără descriere). Maxim 15 ingrediente. JSON format:\n"
        "{\"ingredients\": [\"roșii\", \"brânză\", \"ouă\"]}"
    )

    msg = UserMessage(text=prompt, file_contents=[ImageContent(image_base64=raw)])
    response = await chat.send_message(msg)
    text = response if isinstance(response, str) else str(response)
    try:
        data = json.loads(text)
    except Exception:
        m = re.search(r"\{[\s\S]*\}", text)
        if not m:
            raise HTTPException(status_code=500, detail="Nu am putut analiza imaginea")
        data = json.loads(m.group(0))
    ings = data.get("ingredients") or []
    ings = [str(i).strip().lower() for i in ings if str(i).strip()]
    return {"ingredients": ings[:15]}


# =====================================================
# CHAT WITH CHEF AI (on a recipe)
# =====================================================
class ChefChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


@api_router.get("/recipes/{recipe_id}/chat")
async def get_chat_history(recipe_id: str, user: dict = Depends(get_current_user)):
    docs = await db.chef_chats.find(
        {"user_id": user["id"], "recipe_id": recipe_id}, {"_id": 0}
    ).sort("created_at", 1).to_list(200)
    return docs


@api_router.post("/recipes/{recipe_id}/chat")
async def chef_chat(recipe_id: str, body: ChefChatRequest, user: dict = Depends(get_current_user)):
    recipe = await db.recipes.find_one({"id": recipe_id}, {"_id": 0})
    if not recipe:
        raise HTTPException(status_code=404, detail="Rețeta nu a fost găsită")

    # Save user message
    user_msg = {
        "id": str(uuid.uuid4()),
        "user_id": user["id"],
        "recipe_id": recipe_id,
        "role": "user",
        "content": body.message,
        "created_at": now_iso(),
    }
    await db.chef_chats.insert_one(user_msg)

    # Build conversation context
    history = await db.chef_chats.find(
        {"user_id": user["id"], "recipe_id": recipe_id}, {"_id": 0, "role": 1, "content": 1}
    ).sort("created_at", 1).to_list(20)

    system = (
        f"Ești un chef român prietenos. Discuți cu utilizatorul despre o rețetă specifică pe care o gătește. "
        f"Răspunzi scurt, prietenos, doar în română. Maxim 3-4 propoziții pe răspuns.\n\n"
        f"Rețeta: {recipe.get('title')}\n"
        f"Ingrediente folosite: {', '.join(recipe.get('ingredients_used') or [])}\n"
        f"Extra: {', '.join(recipe.get('ingredients_extra') or [])}\n"
        f"Timp: {recipe.get('cooking_time_minutes')} min · Porții: {recipe.get('servings')} · Calorii: {recipe.get('calories_per_serving')}/porție\n"
        f"Pași: {' | '.join(recipe.get('steps') or [])}"
    )

    chat = LlmChat(
        api_key=EMERGENT_LLM_KEY,
        session_id=f"chef-{user['id']}-{recipe_id}",
        system_message=system,
    ).with_model("anthropic", "claude-sonnet-4-5-20250929")

    # Replay last few messages so the model has context
    convo_recap = ""
    for h in history[:-1][-10:]:
        prefix = "User" if h["role"] == "user" else "Chef"
        convo_recap += f"{prefix}: {h['content']}\n"

    full = f"{convo_recap}User: {body.message}\nChef:"
    msg = UserMessage(text=full)
    try:
        response = await chat.send_message(msg)
        text = (response if isinstance(response, str) else str(response)).strip()
    except Exception as e:
        logger.warning("Chef chat LLM failed: %s", e)
        text = "Nu pot răspunde momentan, dar revin imediat! Încearcă din nou în câteva secunde."

    assistant_msg = {
        "id": str(uuid.uuid4()),
        "user_id": user["id"],
        "recipe_id": recipe_id,
        "role": "assistant",
        "content": text,
        "created_at": now_iso(),
    }
    await db.chef_chats.insert_one(assistant_msg)
    return {"role": "assistant", "content": text, "created_at": assistant_msg["created_at"]}


# =====================================================
# RECIPE REMIX
# =====================================================
REMIX_TYPES = {
    "spicy": "Fă rețeta mai PICANTĂ (adaugă ardei iute, condimente picante, păstrează structura).",
    "healthy": "Fă rețeta mai SĂNĂTOASĂ (mai puține calorii, mai multe legume, gătit la abur/cuptor în loc de prăjit).",
    "fast": "Fă rețeta mai RAPIDĂ (sub 20 min, pași simpli, scurtează gătitul).",
    "vegan": "Transformă rețeta în VARIANTĂ VEGANĂ (înlocuiește produsele animale).",
    "gourmet": "Fă o versiune mai PRETENȚIOASĂ / RESTAURANT (plating, ingrediente premium, tehnică).",
}


class RemixRequest(BaseModel):
    remix_type: Literal["spicy", "healthy", "fast", "vegan", "gourmet"]


@api_router.post("/recipes/{recipe_id}/remix")
async def remix_recipe(
    recipe_id: str,
    body: RemixRequest,
    background_tasks: BackgroundTasks,
    user: dict = Depends(get_current_user),
):
    original = await db.recipes.find_one({"id": recipe_id}, {"_id": 0})
    if not original:
        raise HTTPException(status_code=404, detail="Rețeta nu a fost găsită")
    if not await _user_can_access_recipe(user["id"], recipe_id):
        raise HTTPException(status_code=403, detail="Nu poți remix-a această rețetă")

    instruction = REMIX_TYPES[body.remix_type]
    profile = user.get("profile") or {}
    prompt = f"""
Pornind de la rețeta originală de mai jos, generează O SINGURĂ versiune nouă.
{instruction}
Păstrează cât mai mult din ingredientele originale ale utilizatorului.

REȚETA ORIGINALĂ:
- Titlu: {original.get('title')}
- Ingrediente folosite: {', '.join(original.get('ingredients_used') or [])}
- Ingrediente extra: {', '.join(original.get('ingredients_extra') or [])}
- Pași: {' | '.join(original.get('steps') or [])}

Profil utilizator: {_build_profile_context(profile)}

Răspunde STRICT cu JSON (fără ```):
{{
  "recipes": [
    {{
      "title": "Titlu nou",
      "description": "Descriere scurtă",
      "match_percentage": 90,
      "cooking_time_minutes": 20,
      "difficulty": "ușor | mediu | avansat",
      "servings": 2,
      "calories_per_serving": 380,
      "ingredients_used": ["..."],
      "ingredients_extra": ["..."],
      "steps": ["Pas 1...", "..."],
      "tags": ["remix", "{body.remix_type}"],
      "nutrition_note": "...",
      "image_query": "scurt prompt EN pentru imagine"
    }}
  ]
}}
"""
    chat = LlmChat(
        api_key=EMERGENT_LLM_KEY,
        session_id=f"remix-{uuid.uuid4()}",
        system_message="Ești un chef român creativ. Răspunzi STRICT în JSON valid, fără text suplimentar.",
    ).with_model("anthropic", "claude-sonnet-4-5-20250929")

    response = await chat.send_message(UserMessage(text=prompt))
    text = response if isinstance(response, str) else str(response)
    try:
        data = json.loads(text)
    except Exception:
        m = re.search(r"\{[\s\S]*\}", text)
        if not m:
            raise HTTPException(status_code=500, detail="Nu am putut crea remix-ul")
        data = json.loads(m.group(0))

    remix_list = data.get("recipes") or []
    if not remix_list:
        raise HTTPException(status_code=500, detail="Nu am putut crea remix-ul")
    r = remix_list[0]
    rid = str(uuid.uuid4())
    image_query = r.get("image_query") or r.get("title", "food")
    recipe_doc = {
        "id": rid,
        "title": r.get("title", "Rețetă (remix)"),
        "description": r.get("description", ""),
        "image_url": _recipe_image_url(rid),
        "image_fallback_url": _unsplash_fallback(rid),
        "image_storage_path": None,
        "image_query": image_query,
        "match_percentage": int(r.get("match_percentage") or 85),
        "cooking_time_minutes": int(r.get("cooking_time_minutes") or 25),
        "difficulty": r.get("difficulty") or "ușor",
        "servings": int(r.get("servings") or 2),
        "calories_per_serving": int(r.get("calories_per_serving") or 400),
        "ingredients_used": r.get("ingredients_used") or [],
        "ingredients_extra": r.get("ingredients_extra") or [],
        "steps": r.get("steps") or [],
        "tags": (r.get("tags") or []) + [f"remix:{body.remix_type}"],
        "nutrition_note": r.get("nutrition_note"),
        "created_by_user_id": user["id"],
        "created_at": now_iso(),
        "share_token": None,
        "share_enabled": False,
        "remix_of_recipe_id": recipe_id,
        "remix_type": body.remix_type,
    }
    await db.recipes.insert_one(recipe_doc)
    # link as a single-recipe generation so the user can find it in history
    await db.generations.insert_one({
        "id": str(uuid.uuid4()),
        "user_id": user["id"],
        "ingredients": original.get("ingredients_used") or [],
        "craving": f"remix:{body.remix_type}",
        "created_at": now_iso(),
        "recipe_ids": [rid],
    })
    background_tasks.add_task(_persist_and_update_recipe_image, rid, image_query)
    # update streak + stats for remix-only users too
    await _update_user_streak_and_stats(user["id"])
    return {k: recipe_doc[k] for k in recipe_doc if k != "_id"}


# =====================================================
# SHOPPING LIST
# =====================================================
@api_router.get("/recipes/{recipe_id}/shopping-list")
async def shopping_list(recipe_id: str, user: dict = Depends(get_current_user)):
    recipe = await db.recipes.find_one({"id": recipe_id}, {"_id": 0})
    if not recipe:
        raise HTTPException(status_code=404, detail="Rețeta nu a fost găsită")
    if not await _user_can_access_recipe(user["id"], recipe_id):
        raise HTTPException(status_code=404, detail="Rețeta nu a fost găsită")
    items = recipe.get("ingredients_extra") or []
    text = f"🛒 Listă cumpărături pentru: {recipe.get('title')}\n\n" + "\n".join(f"☐ {i}" for i in items)
    return {"title": recipe.get("title"), "items": items, "share_text": text}


# =====================================================
# PUBLIC EXPLORE + SHARE OG
# =====================================================
@api_router.get("/public/explore")
async def public_explore(limit: int = Query(default=24, ge=1, le=50)):
    docs = await db.recipes.find(
        {"share_enabled": True},
        {"_id": 0, "id": 1, "title": 1, "description": 1, "image_url": 1, "image_fallback_url": 1,
         "match_percentage": 1, "cooking_time_minutes": 1, "calories_per_serving": 1, "servings": 1,
         "tags": 1, "share_token": 1, "created_at": 1},
    ).sort("created_at", -1).to_list(limit)
    return docs


@app.get("/api/share/{share_token}", response_class=HTMLResponse)
async def share_html(share_token: str, request: Request):
    doc = await db.recipes.find_one(
        {"share_token": share_token, "share_enabled": True},
        {"_id": 0, "title": 1, "description": 1, "image_url": 1, "image_fallback_url": 1, "id": 1},
    )
    if not doc:
        return HTMLResponse("<html><body><h1>Rețetă indisponibilă</h1></body></html>", status_code=404)
    title = doc.get("title", "Rețetă Cook It Up")
    desc = doc.get("description", "")
    img = doc.get("image_url", "") or ""
    # Build absolute URL (required by OG crawlers like WhatsApp/Discord/Facebook).
    proto = request.headers.get("x-forwarded-proto", request.url.scheme or "https")
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or request.url.netloc
    base = f"{proto}://{host}"
    if img.startswith("/"):
        img_abs = f"{base}{img}"
    elif img.startswith("http"):
        img_abs = img
    else:
        img_abs = doc.get("image_fallback_url") or ""
    target = f"{base}/r/{share_token}"
    html = f"""<!doctype html>
<html lang="ro">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>{title} · Cook It Up</title>
  <meta name="description" content="{desc}" />
  <meta property="og:type" content="article" />
  <meta property="og:title" content="{title}" />
  <meta property="og:description" content="{desc}" />
  <meta property="og:image" content="{img_abs}" />
  <meta property="og:image:width" content="720" />
  <meta property="og:image:height" content="480" />
  <meta property="og:url" content="{target}" />
  <meta property="og:site_name" content="Cook It Up" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{title}" />
  <meta name="twitter:description" content="{desc}" />
  <meta name="twitter:image" content="{img_abs}" />
  <meta http-equiv="refresh" content="0; url=/r/{share_token}" />
  <link rel="canonical" href="{target}" />
</head>
<body style="font-family:system-ui;padding:40px;text-align:center;">
  <h1>{title}</h1>
  <p>{desc}</p>
  <p><a href="/r/{share_token}">Deschide rețeta →</a></p>
</body>
</html>"""
    return HTMLResponse(content=html)


# =====================================================
# SHARE CARD GENERATION (Instagram Story 1080x1920)
# =====================================================
def _wrap_text(draw, text, font, max_width):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if draw.textlength(test, font=font) <= max_width:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _generate_share_card(recipe: dict) -> bytes:
    W, H = 1080, 1920
    img = Image.new("RGB", (W, H), (255, 253, 247))
    draw = ImageDraw.Draw(img)

    # Try to load the recipe image
    bg = None
    try:
        path = recipe.get("image_storage_path")
        if path:
            got = storage_get(path)
            if got:
                content, _ = got
                bg = Image.open(BytesIO(content)).convert("RGB")
        if not bg:
            url = recipe.get("image_fallback_url")
            if url:
                r = requests.get(url, timeout=10)
                if r.status_code == 200:
                    bg = Image.open(BytesIO(r.content)).convert("RGB")
    except Exception as e:
        logger.warning("share card bg load failed: %s", e)
    if bg:
        # crop & paste centered on top half
        bg_w, bg_h = bg.size
        target_w, target_h = W, int(H * 0.55)
        ratio = max(target_w / bg_w, target_h / bg_h)
        nw, nh = int(bg_w * ratio), int(bg_h * ratio)
        bg = bg.resize((nw, nh), Image.LANCZOS)
        # center crop to (W, target_h)
        left = (nw - target_w) // 2
        top = (nh - target_h) // 2
        bg = bg.crop((left, top, left + target_w, top + target_h))
        img.paste(bg, (0, 0))

    # gradient overlay at bottom of image area
    overlay = Image.new("RGBA", (W, 200), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    for i in range(200):
        a = int(180 * (i / 200))
        od.line([(0, i), (W, i)], fill=(45, 49, 66, a))
    img.paste(overlay, (0, int(H * 0.55) - 200), overlay)

    # Bottom panel
    panel_top = int(H * 0.55)
    draw.rectangle([0, panel_top, W, H], fill=(255, 253, 247))

    # Try to load fonts (fallback to default)
    def _load(size):
        for path in [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]:
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
        return ImageFont.load_default()

    f_brand = _load(40)
    f_title = _load(76)
    f_meta = _load(40)
    f_body = _load(34)

    # brand pill
    pill_text = "🍳 Cook It Up"
    draw.rectangle([60, panel_top + 50, 460, panel_top + 130], fill=(255, 87, 34))
    draw.text((90, panel_top + 70), pill_text, fill=(255, 255, 255), font=f_brand)

    # title (wrap)
    title = recipe.get("title", "Rețetă")
    title_lines = _wrap_text(draw, title, f_title, W - 120)[:3]
    y = panel_top + 170
    for line in title_lines:
        draw.text((60, y), line, fill=(45, 49, 66), font=f_title)
        y += 90

    # meta row
    meta = f"⏱ {recipe.get('cooking_time_minutes', 30)} min   ·   🔥 {recipe.get('calories_per_serving', 400)} kcal   ·   🍽 {recipe.get('servings', 2)} porții"
    draw.text((60, y + 20), meta, fill=(92, 97, 122), font=f_meta)
    y += 100

    # description (wrap)
    desc = recipe.get("description", "")
    if desc:
        desc_lines = _wrap_text(draw, desc, f_body, W - 120)[:4]
        for line in desc_lines:
            draw.text((60, y), line, fill=(92, 97, 122), font=f_body)
            y += 50

    # footer CTA
    draw.rectangle([60, H - 200, W - 60, H - 80], fill=(45, 49, 66))
    draw.text((100, H - 170), "Scanează & primește 3 rețete din ce ai în casă →", fill=(255, 255, 255), font=f_meta)
    draw.text((100, H - 60), "cookitup.ro", fill=(255, 87, 34), font=f_meta)

    out = BytesIO()
    img.save(out, format="JPEG", quality=85)
    return out.getvalue()


@app.get("/api/recipes/{recipe_id}/share-card.jpg")
async def share_card(recipe_id: str):
    doc = await db.recipes.find_one({"id": recipe_id}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="Not found")
    if not doc.get("share_enabled"):
        # only allow share card for enabled-share recipes
        raise HTTPException(status_code=403, detail="Rețeta nu este publică")
    content = await asyncio.to_thread(_generate_share_card, doc)
    return Response(
        content=content,
        media_type="image/jpeg",
        headers={"Cache-Control": "public, max-age=86400"},
    )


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

        # backfill stats for pre-v3 users (total_generations from generations collection)
        async for u in db.users.find({"total_generations": {"$in": [None, 0]}}, {"_id": 0, "id": 1}):
            uid = u.get("id")
            if not uid:
                continue
            count = await db.generations.count_documents({"user_id": uid})
            if count > 0:
                # find latest generation date
                last_gen = await db.generations.find_one(
                    {"user_id": uid}, {"_id": 0, "created_at": 1}, sort=[("created_at", -1)]
                )
                last_date = None
                if last_gen and last_gen.get("created_at"):
                    try:
                        last_date = datetime.fromisoformat(last_gen["created_at"]).date().isoformat()
                    except Exception:
                        last_date = None
                update = {"total_generations": count}
                if last_date:
                    update["last_cook_date"] = last_date
                await db.users.update_one({"id": uid}, {"$set": update})
                # recompute badges
                await _check_and_award_badges(uid, count, int((await db.users.find_one({"id": uid})).get("streak_days") or 0))

        logger.info("Startup migrations done")
    except Exception as e:
        logger.warning("Startup migration warning: %s", e)


@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
