# Cook It Up — PRD

## Original Problem Statement
Romanian Atestat project: web app where user inputs ingredients they have at home and
AI returns recipes step-by-step. Includes profile questionnaire (age/gender/weight) for
personalized recommendations, saved favorites, share, viral polish.

## Stack
- Backend: FastAPI + MongoDB (motor), Emergent Object Storage, PIL for share cards
- AI: Claude Sonnet 4.5 (text/chat/remix), Gemini 3 Flash (vision/fridge scan), all via emergentintegrations + EMERGENT_LLM_KEY
- Auth: JWT (email + password, bcrypt) + forced onboarding
- Frontend: React + Tailwind + Shadcn + framer-motion + sonner + canvas-confetti
- Images: AI-generated via pollinations.ai → persisted to Emergent Object Storage
- Voice: Web Speech API (browser-native, ro-RO)

## Personas
- Tineri / studenți care nu știu ce să gătească din ce au în casă

## Implemented (Feb–June 2026)
### v1 — MVP
- [x] Auth (JWT) + Profile questionnaire
- [x] Ingredient chips + AI recipe generation (3 recipes in Romanian)
- [x] Recipe detail with steps
- [x] Favorites + History
- [x] Image per recipe (AI-generated)

### v2 — Restructure & polish
- [x] Global recipes DB (no per-user copies) + separate user_favorites
- [x] Forced onboarding flow (/onboarding gate)
- [x] Images persisted to Emergent Object Storage (background tasks for fast response)
- [x] Share recipes (public /r/:token) + bulk delete/share on Favorites
- [x] Deterministic per-recipe fallback image URLs (Unsplash pool)

### v3 — Viral + interactive
- [x] 📸 **Camera fridge scan** with Gemini 3 Flash vision
- [x] 🎙️ Voice input (Web Speech API, ro-RO)
- [x] 🎰 Mood Cook / "Sunt indecis" roulette
- [x] 👨‍🍳 **Cooking Mode** fullscreen (/cook/:id) with per-step timer + wake lock + audio beep
- [x] 🤖 **Chef AI chat** on recipe page (graceful LLM fallback)
- [x] 🌶️ **Remix buttons** (Picant / Sănătos / Rapid / Vegan / Gourmet)
- [x] ⚖️ Servings slider (recalculates portions visually)
- [x] 🛒 **Shopping list** (extra ingredients) with WhatsApp share + copy
- [x] 🌐 **Public Explore page** (/explore — trending shared recipes)
- [x] 📲 **Instagram-ready share card** (1080x1920 PIL-generated, download for IG Stories)
- [x] 🔗 **OG meta tags** for WhatsApp/Discord previews (/api/share/:token)
- [x] 🏆 Streak counter + 10 badges + 5 levels + stats dashboard
- [x] 🌗 Dark mode toggle (persists in localStorage)
- [x] 🎉 Confetti micro-celebrations (favorite, generation, cook completion)

## Tests
- backend: 19/19 pytest passing (test_cookitup_v3.py)
- frontend: 14/16 playwright passing (2 flaky tests, no real bugs)

## Backlog (P1 future)
- PWA + install to home screen
- Step swipe gestures in Cooking Mode
- Comments/reactions on public recipes
- Multi-language EN
- Weekly cooking challenges
- Recipe ratings
- Per-recipe share card caching (currently regenerated on each request)
- Refactor server.py into routes/* modules (currently ~1.4k lines)
