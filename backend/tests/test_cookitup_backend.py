"""Backend tests for Cook It Up API (auth, profile, recipes generation, favorites, history)."""
import os
import uuid
import time
import requests
import pytest

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://what-to-cook-21.preview.emergentagent.com").rstrip("/")
# Fallback: try to read from frontend env file
if not BASE_URL or "preview" not in BASE_URL:
    try:
        with open("/app/frontend/.env") as f:
            for line in f:
                if line.startswith("REACT_APP_BACKEND_URL"):
                    BASE_URL = line.split("=", 1)[1].strip().rstrip("/")
    except Exception:
        pass

API = f"{BASE_URL}/api"

EXISTING_EMAIL = "test@cookitup.ro"
EXISTING_PASSWORD = "Cooking123"


@pytest.fixture(scope="session")
def session():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


@pytest.fixture(scope="session")
def fresh_user(session):
    """Register a brand new user for an isolated test run."""
    email = f"TEST_{uuid.uuid4().hex[:8]}@cookitup.ro"
    payload = {"email": email, "password": "TestPass123", "name": "TEST User"}
    r = session.post(f"{API}/auth/register", json=payload, timeout=30)
    assert r.status_code == 200, f"register failed: {r.status_code} {r.text}"
    data = r.json()
    assert "token" in data and "user" in data
    assert data["user"]["email"] == email.lower()
    return {"email": email, "password": "TestPass123", "token": data["token"], "user": data["user"]}


@pytest.fixture(scope="session")
def auth_headers(fresh_user):
    return {"Authorization": f"Bearer {fresh_user['token']}", "Content-Type": "application/json"}


# -------- Root / Health --------
def test_root(session):
    r = session.get(f"{API}/", timeout=15)
    assert r.status_code == 200
    assert r.json().get("status") == "ok"


# -------- Auth --------
def test_login_existing_user(session):
    r = session.post(f"{API}/auth/login", json={"email": EXISTING_EMAIL, "password": EXISTING_PASSWORD}, timeout=15)
    # Existing user may or may not exist; if not, try registering it
    if r.status_code == 401:
        reg = session.post(f"{API}/auth/register", json={"email": EXISTING_EMAIL, "password": EXISTING_PASSWORD, "name": "Test User"}, timeout=15)
        assert reg.status_code in (200, 400), reg.text
        r = session.post(f"{API}/auth/login", json={"email": EXISTING_EMAIL, "password": EXISTING_PASSWORD}, timeout=15)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "token" in data
    assert data["user"]["email"] == EXISTING_EMAIL


def test_login_wrong_password(session):
    r = session.post(f"{API}/auth/login", json={"email": EXISTING_EMAIL, "password": "wrong-bad"}, timeout=15)
    assert r.status_code == 401


def test_duplicate_register(session, fresh_user):
    r = session.post(f"{API}/auth/register", json={"email": fresh_user["email"], "password": "anotherpw", "name": "Other"}, timeout=15)
    assert r.status_code == 400


def test_me_with_token(session, auth_headers, fresh_user):
    r = session.get(f"{API}/auth/me", headers=auth_headers, timeout=15)
    assert r.status_code == 200
    data = r.json()
    assert data["email"] == fresh_user["email"].lower()
    assert data["name"] == "TEST User"
    assert "profile" in data


def test_me_no_token(session):
    r = requests.get(f"{API}/auth/me", timeout=15)
    assert r.status_code in (401, 403)


def test_me_bad_token(session):
    r = requests.get(f"{API}/auth/me", headers={"Authorization": "Bearer not.a.real.token"}, timeout=15)
    assert r.status_code == 401


# -------- Profile --------
def test_update_profile(session, auth_headers):
    payload = {"age": 22, "gender": "masculin", "weight_kg": 75.5, "height_cm": 180, "diet": "normal", "goal": "masa_musculara"}
    r = session.put(f"{API}/profile", headers=auth_headers, json=payload, timeout=15)
    assert r.status_code == 200, r.text
    data = r.json()
    p = data["profile"]
    assert p["age"] == 22
    assert p["gender"] == "masculin"
    assert p["weight_kg"] == 75.5
    assert p["height_cm"] == 180
    assert p["goal"] == "masa_musculara"

    # Verify persistence via /me
    me = session.get(f"{API}/auth/me", headers=auth_headers, timeout=15).json()
    assert me["profile"]["age"] == 22
    assert me["profile"]["goal"] == "masa_musculara"


def test_update_profile_no_auth(session):
    r = requests.put(f"{API}/profile", json={"age": 22}, timeout=15)
    assert r.status_code in (401, 403)


# -------- Recipes Generation (slow, calls Claude) --------
@pytest.fixture(scope="session")
def generated(session, auth_headers):
    body = {"ingredients": ["ouă", "brânză", "roșii"], "craving": "Rapid"}
    r = session.post(f"{API}/recipes/generate", headers=auth_headers, json=body, timeout=120)
    assert r.status_code == 200, f"generate failed: {r.status_code} {r.text}"
    data = r.json()
    assert "generation_id" in data
    assert isinstance(data["recipes"], list)
    assert len(data["recipes"]) >= 1
    return data


def test_generate_recipes_structure(generated):
    recipes = generated["recipes"]
    assert 1 <= len(recipes) <= 3
    r0 = recipes[0]
    for key in ["id", "title", "description", "image_url", "match_percentage", "cooking_time_minutes",
                "difficulty", "servings", "calories_per_serving", "ingredients_used", "ingredients_extra",
                "steps", "tags"]:
        assert key in r0, f"missing key {key}"
    assert isinstance(r0["steps"], list) and len(r0["steps"]) >= 1
    assert 0 <= r0["match_percentage"] <= 100
    assert "pollinations.ai" in r0["image_url"]
    # Romanian content heuristic
    all_text = (r0["title"] + " " + r0["description"] + " " + " ".join(r0["steps"])).lower()
    romanian_hints = ["ă", "â", "ț", "ș", "î", " si ", " cu ", " la ", " de "]
    assert any(h in all_text for h in romanian_hints), f"Output not in Romanian: {all_text[:200]}"


def test_generate_no_auth(session):
    r = requests.post(f"{API}/recipes/generate", json={"ingredients": ["ouă"]}, timeout=30)
    assert r.status_code in (401, 403)


def test_get_recipe_by_id(session, auth_headers, generated):
    rid = generated["recipes"][0]["id"]
    r = session.get(f"{API}/recipes/{rid}", headers=auth_headers, timeout=15)
    assert r.status_code == 200
    doc = r.json()
    assert doc["id"] == rid
    assert "_id" not in doc


def test_get_recipe_other_user_404(session, auth_headers, generated):
    # Other user
    other_email = f"TEST_other_{uuid.uuid4().hex[:6]}@cookitup.ro"
    reg = session.post(f"{API}/auth/register", json={"email": other_email, "password": "AnotherPw1", "name": "Other"}, timeout=15)
    assert reg.status_code == 200
    other_headers = {"Authorization": f"Bearer {reg.json()['token']}", "Content-Type": "application/json"}
    rid = generated["recipes"][0]["id"]
    r = session.get(f"{API}/recipes/{rid}", headers=other_headers, timeout=15)
    assert r.status_code == 404


def test_get_recipe_not_found(session, auth_headers):
    r = session.get(f"{API}/recipes/{uuid.uuid4()}", headers=auth_headers, timeout=15)
    assert r.status_code == 404


def test_toggle_favorite(session, auth_headers, generated):
    rid = generated["recipes"][0]["id"]
    r1 = session.post(f"{API}/recipes/{rid}/favorite", headers=auth_headers, timeout=15)
    assert r1.status_code == 200
    assert r1.json()["is_favorite"] is True

    # Verify in favorites list
    favs = session.get(f"{API}/recipes/favorites/list", headers=auth_headers, timeout=15)
    assert favs.status_code == 200
    fav_ids = [f["id"] for f in favs.json()]
    assert rid in fav_ids

    # Toggle off
    r2 = session.post(f"{API}/recipes/{rid}/favorite", headers=auth_headers, timeout=15)
    assert r2.status_code == 200
    assert r2.json()["is_favorite"] is False


def test_history(session, auth_headers, generated):
    r = session.get(f"{API}/recipes/history/list", headers=auth_headers, timeout=15)
    assert r.status_code == 200
    items = r.json()
    assert isinstance(items, list) and len(items) >= 1
    h0 = items[0]
    assert "id" in h0 and "ingredients" in h0 and "recipes" in h0
    assert isinstance(h0["recipes"], list) and len(h0["recipes"]) >= 1
    # preview includes title and image
    assert "title" in h0["recipes"][0]
    assert "image_url" in h0["recipes"][0]


def test_favorites_no_auth(session):
    r = requests.get(f"{API}/recipes/favorites/list", timeout=15)
    assert r.status_code in (401, 403)


def test_history_no_auth(session):
    r = requests.get(f"{API}/recipes/history/list", timeout=15)
    assert r.status_code in (401, 403)
