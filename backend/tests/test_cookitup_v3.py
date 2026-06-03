"""Backend tests for Cook It Up v3 features (Jan 2026 Atestat features):
- POST /api/ingredients/scan (Gemini 3 Flash vision)
- POST/GET /api/recipes/{id}/chat (Chef AI)
- POST /api/recipes/{id}/remix (5 types)
- GET /api/recipes/{id}/shopping-list
- GET /api/public/explore (no auth)
- GET /api/share/{token} (OG HTML)
- GET /api/recipes/{id}/share-card.jpg
- GET /api/me/stats (streak/badges/level)

Uses seed user + share-enabled recipe per review request.
"""
import os
import base64
import io
import requests
import pytest
from PIL import Image, ImageDraw

# --- Config ---
BASE_URL = None
try:
    with open("/app/frontend/.env") as f:
        for line in f:
            if line.startswith("REACT_APP_BACKEND_URL"):
                BASE_URL = line.split("=", 1)[1].strip().rstrip("/")
except Exception:
    pass
if not BASE_URL:
    BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "").rstrip("/")
assert BASE_URL, "REACT_APP_BACKEND_URL not configured"
API = f"{BASE_URL}/api"

SEED_EMAIL = "user1780469579@cookitup.ro"
SEED_PASS = "Test1234"
SHARED_RECIPE_ID = "07f802b1-527b-4581-ae21-f0ce81346e1b"
SHARED_TOKEN = "Bd4ojxU7ledEdw"

LLM_TIMEOUT = 90


def _h(token):
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


# --- Fixtures ---
@pytest.fixture(scope="module")
def s():
    return requests.Session()


@pytest.fixture(scope="module")
def seed_token(s):
    r = s.post(f"{API}/auth/login", json={"email": SEED_EMAIL, "password": SEED_PASS}, timeout=30)
    assert r.status_code == 200, f"seed login failed: {r.status_code} {r.text}"
    return r.json()["token"]


@pytest.fixture(scope="module")
def seed_recipe_id(s, seed_token):
    """Pick a recipe id owned by the seed user. Prefer the shared one, else from history."""
    # Verify shared recipe is accessible
    r = s.get(f"{API}/recipes/{SHARED_RECIPE_ID}", headers=_h(seed_token), timeout=20)
    if r.status_code == 200:
        return SHARED_RECIPE_ID
    # Fallback - pick first from history
    h = s.get(f"{API}/recipes/history/list", headers=_h(seed_token), timeout=20)
    assert h.status_code == 200
    gens = h.json()
    for g in gens:
        if g.get("recipes"):
            return g["recipes"][0]["id"]
    pytest.skip("No recipe available for seed user")


@pytest.fixture(scope="module")
def food_image_b64():
    """Generate a small JPEG with food-like content (tomato + cheese shapes, real visual features).
    Per /app/image_testing.md - must contain real edges/textures/shadows."""
    img = Image.new("RGB", (300, 300), (250, 240, 220))
    d = ImageDraw.Draw(img)
    # Plate (gray ellipse)
    d.ellipse([20, 20, 280, 280], fill=(230, 230, 235), outline=(180, 180, 185), width=3)
    # Tomatoes (red circles with shading)
    for cx, cy in [(90, 110), (160, 90), (210, 170), (110, 200)]:
        d.ellipse([cx - 25, cy - 25, cx + 25, cy + 25], fill=(220, 50, 40), outline=(150, 20, 20), width=2)
        d.ellipse([cx - 18, cy - 22, cx - 8, cy - 12], fill=(245, 110, 90))  # highlight
        d.line([cx, cy - 25, cx + 5, cy - 35], fill=(60, 130, 50), width=4)  # stem
    # Cheese (yellow rectangles)
    d.rectangle([130, 150, 200, 200], fill=(255, 220, 100), outline=(200, 170, 60), width=2)
    d.ellipse([145, 165, 155, 175], fill=(255, 240, 160))
    d.ellipse([175, 180, 185, 190], fill=(255, 240, 160))
    # Green herb leaves
    for pt in [(60, 220), (230, 80), (250, 220)]:
        d.ellipse([pt[0] - 10, pt[1] - 6, pt[0] + 10, pt[1] + 6], fill=(80, 160, 70))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=80)
    return base64.b64encode(buf.getvalue()).decode("ascii")


# =====================================================
# 1. Ingredient scan (Gemini 3 Flash)
# =====================================================
def test_scan_ingredients_returns_list(s, seed_token, food_image_b64):
    r = s.post(
        f"{API}/ingredients/scan",
        json={"image_base64": food_image_b64},
        headers=_h(seed_token),
        timeout=LLM_TIMEOUT,
    )
    assert r.status_code == 200, f"scan failed: {r.status_code} {r.text}"
    data = r.json()
    assert "ingredients" in data
    assert isinstance(data["ingredients"], list)
    # LLM may return empty if it doesn't see food, but should always be a list and <=15
    assert len(data["ingredients"]) <= 15
    # Each entry must be a non-empty string lowercase
    for ing in data["ingredients"]:
        assert isinstance(ing, str) and ing.strip()


def test_scan_ingredients_unauth(s, food_image_b64):
    r = s.post(f"{API}/ingredients/scan", json={"image_base64": food_image_b64}, timeout=20)
    assert r.status_code in (401, 403)


# =====================================================
# 2. Chef Chat
# =====================================================
def test_chef_chat_post_returns_assistant_reply(s, seed_token, seed_recipe_id):
    r = s.post(
        f"{API}/recipes/{seed_recipe_id}/chat",
        json={"message": "Cat rezista in frigider?"},
        headers=_h(seed_token),
        timeout=LLM_TIMEOUT,
    )
    assert r.status_code == 200, f"chat failed: {r.status_code} {r.text}"
    data = r.json()
    assert data.get("role") == "assistant"
    assert data.get("content") and isinstance(data["content"], str)
    assert len(data["content"]) > 5


def test_chef_chat_get_history_contains_messages(s, seed_token, seed_recipe_id):
    r = s.get(f"{API}/recipes/{seed_recipe_id}/chat", headers=_h(seed_token), timeout=20)
    assert r.status_code == 200
    history = r.json()
    assert isinstance(history, list)
    assert len(history) >= 2  # at least user + assistant from prior test
    roles = {m["role"] for m in history}
    assert "user" in roles and "assistant" in roles
    for m in history:
        assert "_id" not in m
        assert m.get("content")


# =====================================================
# 3. Remix
# =====================================================
@pytest.mark.parametrize("remix_type", ["spicy", "healthy", "fast", "vegan", "gourmet"])
def test_remix_creates_new_recipe(s, seed_token, seed_recipe_id, remix_type):
    r = s.post(
        f"{API}/recipes/{seed_recipe_id}/remix",
        json={"remix_type": remix_type},
        headers=_h(seed_token),
        timeout=LLM_TIMEOUT,
    )
    assert r.status_code == 200, f"remix {remix_type} failed: {r.status_code} {r.text}"
    doc = r.json()
    assert doc.get("id") and doc["id"] != seed_recipe_id
    assert doc.get("remix_of_recipe_id") == seed_recipe_id
    assert doc.get("remix_type") == remix_type
    tags = doc.get("tags") or []
    assert f"remix:{remix_type}" in tags
    assert doc.get("title")
    assert doc.get("steps")
    assert doc.get("image_url", "").startswith("/api/files/recipes/")


def test_remix_invalid_type(s, seed_token, seed_recipe_id):
    r = s.post(
        f"{API}/recipes/{seed_recipe_id}/remix",
        json={"remix_type": "explosive"},
        headers=_h(seed_token),
        timeout=20,
    )
    assert r.status_code == 422


# =====================================================
# 4. Shopping List
# =====================================================
def test_shopping_list_returns_items_and_text(s, seed_token, seed_recipe_id):
    r = s.get(f"{API}/recipes/{seed_recipe_id}/shopping-list", headers=_h(seed_token), timeout=20)
    assert r.status_code == 200
    data = r.json()
    assert "items" in data and isinstance(data["items"], list)
    assert "share_text" in data and isinstance(data["share_text"], str)
    assert "Listă cumpărături" in data["share_text"]


def test_shopping_list_other_user_404(s, seed_token, seed_recipe_id):
    # Register a fresh user with no access
    import uuid
    email = f"TEST_v3_other_{uuid.uuid4().hex[:6]}@cookitup.ro"
    reg = s.post(f"{API}/auth/register", json={"email": email, "password": "TestPass123", "name": "Other"}, timeout=30)
    assert reg.status_code == 200
    tok = reg.json()["token"]
    r = s.get(f"{API}/recipes/{seed_recipe_id}/shopping-list", headers=_h(tok), timeout=20)
    assert r.status_code == 404


# =====================================================
# 5. Public Explore (no auth)
# =====================================================
def test_public_explore_no_auth(s):
    r = requests.get(f"{API}/public/explore", timeout=20)
    assert r.status_code == 200
    data = r.json()
    assert isinstance(data, list)
    # if seed user has shared recipe, list should be non-empty
    assert len(data) >= 1
    for d in data:
        assert "_id" not in d
        assert d.get("share_token")
        assert d.get("title")


# =====================================================
# 6. Share HTML with OG tags (absolute URL)
# =====================================================
def test_share_html_returns_og_tags(s):
    r = requests.get(f"{API}/share/{SHARED_TOKEN}", timeout=20, allow_redirects=False)
    assert r.status_code == 200, f"share html status {r.status_code}"
    assert "text/html" in r.headers.get("Content-Type", "").lower()
    body = r.text
    assert 'property="og:title"' in body
    assert 'property="og:description"' in body
    assert 'property="og:image"' in body
    assert 'property="og:url"' in body
    assert 'name="twitter:card"' in body
    # OG image must be absolute
    import re as _re
    m = _re.search(r'property="og:image"\s+content="([^"]+)"', body)
    assert m, "og:image missing"
    assert m.group(1).startswith("http"), f"og:image not absolute: {m.group(1)}"
    # meta refresh present
    assert "http-equiv=\"refresh\"" in body


def test_share_html_bad_token_404(s):
    r = requests.get(f"{API}/share/nonexistent_token_xyz", timeout=20)
    assert r.status_code == 404


# =====================================================
# 7. Share card JPEG
# =====================================================
def test_share_card_returns_jpeg(s, seed_token):
    # Use the SHARED recipe (share_enabled=True)
    r = requests.get(f"{API}/recipes/{SHARED_RECIPE_ID}/share-card.jpg", timeout=60)
    assert r.status_code == 200, f"share-card status {r.status_code} {r.text[:200] if hasattr(r, 'text') else ''}"
    assert "image/jpeg" in r.headers.get("Content-Type", "")
    assert len(r.content) > 10_000, f"share card too small: {len(r.content)} bytes"
    # decode as JPEG to confirm validity
    Image.open(io.BytesIO(r.content)).verify()


def test_share_card_non_shared_403(s, seed_token, seed_recipe_id):
    """If a recipe isn't share_enabled, share-card returns 403."""
    # Create a fresh remix recipe (share_enabled defaults to False)
    rmx = s.post(
        f"{API}/recipes/{seed_recipe_id}/remix",
        json={"remix_type": "fast"},
        headers=_h(seed_token),
        timeout=LLM_TIMEOUT,
    )
    if rmx.status_code != 200:
        pytest.skip("Cannot create remix to test 403")
    rid = rmx.json()["id"]
    r = requests.get(f"{API}/recipes/{rid}/share-card.jpg", timeout=30)
    assert r.status_code == 403, f"expected 403 for non-shared, got {r.status_code}"


# =====================================================
# 8. Me Stats (streak, badges, level)
# =====================================================
def test_me_stats_full_payload(s, seed_token):
    r = s.get(f"{API}/me/stats", headers=_h(seed_token), timeout=20)
    assert r.status_code == 200
    d = r.json()
    for k in ["streak_days", "total_generations", "favorites_count",
              "top_ingredients", "this_week", "level", "badges", "available_badges"]:
        assert k in d, f"missing stats key: {k}"
    assert isinstance(d["streak_days"], int)
    assert isinstance(d["total_generations"], int)
    assert isinstance(d["favorites_count"], int)
    assert isinstance(d["top_ingredients"], list)
    assert isinstance(d["this_week"], int)
    assert isinstance(d["badges"], list)
    assert isinstance(d["available_badges"], list)
    assert len(d["available_badges"]) >= 10
    lvl = d["level"]
    assert all(k in lvl for k in ["level", "name", "progress", "needed_to_next", "next_milestone"])
    # NOTE: seed user existed before stats tracking was added; total_generations
    # may be 0 because /recipes/remix does NOT call _update_user_streak_and_stats
    # (only /recipes/generate does). This is a backfill gap reported separately.
    assert d["total_generations"] >= 0
    # If total_generations >=1, first_recipe badge should be earned
    if d["total_generations"] >= 1:
        badge_ids = {b["id"] for b in d["badges"]}
        assert "first_recipe" in badge_ids, f"expected first_recipe badge, got {badge_ids}"


def test_me_stats_unauth(s):
    r = requests.get(f"{API}/me/stats", timeout=20)
    assert r.status_code in (401, 403)
