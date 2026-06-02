# Cook It Up — PRD

## Original Problem Statement
Romanian Atestat project: web app where user inputs ingredients they have at home and
AI returns recipes step-by-step. Includes profile questionnaire (age/gender/weight) for
personalized recommendations based on past results, saved favorites, etc. Vibrant playful
style. Internet/AI generated images for recipes.

## Stack
- Backend: FastAPI + MongoDB (motor)
- AI: Claude Sonnet 4.5 via emergentintegrations (EMERGENT_LLM_KEY)
- Auth: JWT (email + password, bcrypt)
- Frontend: React + Tailwind + Shadcn + framer-motion + sonner
- Images: AI-generated via pollinations.ai (no key needed)

## Personas
- Tineri / studenți care nu știu ce să gătească din ce au în casă (target: high school / college)

## Core Features (P0) — Done in v1
- [x] Auth: register / login / me (JWT)
- [x] Profile questionnaire: age, gender, weight, height, diet, goal
- [x] Ingredient input (chips + quick add)
- [x] Generate 3 AI recipes in Romanian based on ingredients + profile + craving
- [x] Recipe detail with steps (check off as you cook)
- [x] Favorites (toggle heart)
- [x] History of generations
- [x] Image per recipe (AI image gen)

## Backlog
- P1: Edit / delete account
- P1: Share recipe link
- P1: Shopping list (the "extra" ingredients)
- P2: Voice input for ingredients
- P2: Multi-language (English)
- P2: Rating + review per recipe

## Implemented (Feb 2026)
- Initial MVP delivered (all P0 features).
