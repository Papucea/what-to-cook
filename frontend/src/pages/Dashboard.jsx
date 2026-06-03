import { useState } from "react";
import { Navbar } from "../components/Navbar";
import { RecipeCard } from "../components/RecipeCard";
import { FridgeScan } from "../components/FridgeScan";
import { VoiceInput } from "../components/VoiceInput";
import { Plus, X, Sparkles, Loader2, Refrigerator, Camera, Dices } from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import { toast } from "sonner";
import api from "../lib/api";
import { useAuth } from "../contexts/AuthContext";
import { burstConfetti } from "../lib/confetti";

const QUICK = ["ouă", "roșii", "brânză", "paste", "pui", "ardei", "ceapă", "usturoi", "cartofi", "orez", "morcov", "lapte"];
const CRAVINGS = [
  { id: "satios", label: "Sățios" },
  { id: "rapid", label: "Rapid" },
  { id: "sanatos", label: "Sănătos" },
  { id: "dulce", label: "Dulce" },
  { id: "comfort", label: "Comfort food" },
];

const SURPRISE_POOL = ["ouă", "ceapă", "roșii", "ardei", "pui", "cartofi", "orez", "brânză", "paste", "morcov", "spanac", "usturoi"];
const randPick = (n) => {
  const pool = [...SURPRISE_POOL];
  const out = [];
  while (out.length < n && pool.length) {
    const i = Math.floor(Math.random() * pool.length);
    out.push(pool.splice(i, 1)[0]);
  }
  return out;
};

export default function Dashboard() {
  const { user } = useAuth();
  const [ingredients, setIngredients] = useState([]);
  const [input, setInput] = useState("");
  const [craving, setCraving] = useState("");
  const [maxTime, setMaxTime] = useState("");
  const [loading, setLoading] = useState(false);
  const [recipes, setRecipes] = useState([]);
  const [favIds, setFavIds] = useState(new Set());
  const [scanOpen, setScanOpen] = useState(false);
  const [rouletteSpin, setRouletteSpin] = useState(false);

  const addIngredient = (val) => {
    const v = (val || input).trim().toLowerCase();
    if (!v) return;
    if (ingredients.includes(v)) {
      toast.message("Deja ai adăugat acest ingredient");
      return;
    }
    setIngredients([...ingredients, v]);
    setInput("");
  };

  const addMany = (items) => {
    const fresh = items.filter((i) => !ingredients.includes(i));
    if (fresh.length === 0) {
      toast.message("Le aveai deja pe toate :)");
      return;
    }
    setIngredients([...ingredients, ...fresh]);
    toast.success(`+${fresh.length} ingrediente adăugate`);
  };

  const removeIngredient = (v) => setIngredients(ingredients.filter((x) => x !== v));

  const generate = async (ingsOverride = null, cravingOverride = null) => {
    const ings = ingsOverride || ingredients;
    if (ings.length === 0) {
      toast.error("Adaugă cel puțin un ingredient");
      return;
    }
    setLoading(true);
    setRecipes([]);
    try {
      const { data } = await api.post("/recipes/generate", {
        ingredients: ings,
        craving: cravingOverride !== null ? cravingOverride : craving || null,
        max_time_minutes: maxTime ? parseInt(maxTime) : null,
      });
      setRecipes(data.recipes);
      burstConfetti("sides");
      toast.success(`Am pregătit ${data.recipes.length} rețete pentru tine!`);
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Nu am putut genera rețete. Mai încearcă o dată.");
    } finally {
      setLoading(false);
    }
  };

  const moodRoulette = async () => {
    setRouletteSpin(true);
    const picks = randPick(4);
    setIngredients(picks);
    const moods = ["Sățios", "Rapid", "Sănătos", "Comfort food"];
    const craving = moods[Math.floor(Math.random() * moods.length)];
    setCraving(craving);
    setTimeout(() => {
      setRouletteSpin(false);
      generate(picks, craving);
    }, 1500);
  };

  const toggleFav = async (id) => {
    try {
      const { data } = await api.post(`/recipes/${id}/favorite`);
      setFavIds((prev) => {
        const n = new Set(prev);
        if (data.is_favorite) n.add(id);
        else n.delete(id);
        return n;
      });
      if (data.is_favorite) burstConfetti("default");
      toast.success(data.is_favorite ? "Adăugată la favorite" : "Eliminată din favorite");
    } catch {
      toast.error("Ceva nu a mers bine");
    }
  };

  return (
    <div className="min-h-screen bg-brand-bg" data-testid="dashboard-page">
      <Navbar />
      <main className="max-w-7xl mx-auto px-4 sm:px-6 py-8 sm:py-12">
        <motion.section
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          className="card-soft p-6 sm:p-10"
        >
          <div className="flex items-center gap-3 mb-2">
            <Refrigerator className="w-6 h-6 text-brand-orange" strokeWidth={2.6} />
            <span className="text-sm uppercase tracking-widest text-brand-muted font-bold">Pasul 1</span>
          </div>
          <h1 className="text-3xl sm:text-4xl font-display font-bold mb-2">
            Salut, {user?.name?.split(" ")[0] || "chef"}! Ce ai prin frigider?
          </h1>
          <p className="text-brand-muted mb-6">
            Tastează, vorbește, sau pune-i o poză AI-ului 📸
          </p>

          {/* Big action row */}
          <div className="flex flex-wrap gap-2 mb-4">
            <button
              onClick={() => setScanOpen(true)}
              data-testid="open-scan-btn"
              className="pill bg-brand-ink text-white hover:bg-brand-orange px-5 py-3"
            >
              <Camera className="w-5 h-5" strokeWidth={2.6} />
              Scanează frigiderul
            </button>
            <VoiceInput onResult={addMany} />
            <button
              onClick={moodRoulette}
              disabled={rouletteSpin || loading}
              data-testid="mood-roulette-btn"
              className="pill bg-brand-yellow text-brand-ink hover:bg-brand-orange hover:text-white px-5 py-3 disabled:opacity-60"
            >
              <Dices className={`w-5 h-5 ${rouletteSpin ? "animate-spin" : ""}`} strokeWidth={2.6} />
              Sunt indecis
            </button>
          </div>

          <div className="flex gap-2 mb-4">
            <input
              data-testid="ingredient-input"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault();
                  addIngredient();
                }
              }}
              placeholder="ex: ouă, roșii, brânză..."
              className="flex-1 px-5 py-4 rounded-full border-2 border-brand-line bg-[var(--brand-card)] focus:border-brand-orange focus:outline-none text-base"
            />
            <button
              onClick={() => addIngredient()}
              data-testid="add-ingredient-btn"
              className="pill bg-brand-ink text-white px-5 py-4 hover:bg-brand-orange"
            >
              <Plus className="w-5 h-5" strokeWidth={2.6} />
              Adaugă
            </button>
          </div>

          <div className="flex flex-wrap gap-2 mb-6">
            <span className="text-xs uppercase tracking-widest text-brand-muted w-full mb-1">Sugestii rapide:</span>
            {QUICK.filter((q) => !ingredients.includes(q)).map((q) => (
              <button
                key={q}
                onClick={() => addIngredient(q)}
                data-testid={`quick-add-${q}`}
                className="pill border-2 border-brand-line text-brand-muted hover:border-brand-green hover:text-brand-greenDark"
              >
                + {q}
              </button>
            ))}
          </div>

          {ingredients.length > 0 && (
            <div className="mb-6">
              <div className="text-xs uppercase tracking-widest text-brand-muted mb-2">
                Ingrediente alese ({ingredients.length})
              </div>
              <div className="flex flex-wrap gap-2" data-testid="selected-ingredients">
                <AnimatePresence>
                  {ingredients.map((ing) => (
                    <motion.span
                      key={ing}
                      initial={{ scale: 0, opacity: 0 }}
                      animate={{ scale: 1, opacity: 1 }}
                      exit={{ scale: 0, opacity: 0 }}
                      transition={{ type: "spring", stiffness: 200 }}
                      className="pill bg-brand-green text-white"
                    >
                      {ing}
                      <button
                        onClick={() => removeIngredient(ing)}
                        data-testid={`remove-ingredient-${ing}`}
                        className="hover:rotate-90 transition-transform"
                      >
                        <X className="w-4 h-4" strokeWidth={2.8} />
                      </button>
                    </motion.span>
                  ))}
                </AnimatePresence>
              </div>
            </div>
          )}

          <div className="grid sm:grid-cols-2 gap-6 mb-6">
            <div>
              <div className="text-xs uppercase tracking-widest text-brand-muted mb-2">Am poftă de ceva...</div>
              <div className="flex flex-wrap gap-2">
                {CRAVINGS.map((c) => (
                  <button
                    key={c.id}
                    onClick={() => setCraving(craving === c.label ? "" : c.label)}
                    data-testid={`craving-${c.id}`}
                    className={`pill border-2 transition-all ${
                      craving === c.label
                        ? "bg-brand-orange text-white border-brand-orange"
                        : "border-brand-line text-brand-ink hover:border-brand-orange"
                    }`}
                  >
                    {c.label}
                  </button>
                ))}
              </div>
            </div>
            <div>
              <div className="text-xs uppercase tracking-widest text-brand-muted mb-2">Timp maxim (min)</div>
              <input
                data-testid="max-time-input"
                type="number"
                min="5"
                max="240"
                placeholder="ex: 30"
                value={maxTime}
                onChange={(e) => setMaxTime(e.target.value)}
                className="w-full px-5 py-3 rounded-full border-2 border-brand-line bg-[var(--brand-card)] focus:border-brand-orange focus:outline-none"
              />
            </div>
          </div>

          <button
            onClick={() => generate()}
            disabled={loading || ingredients.length === 0}
            data-testid="generate-recipes-btn"
            className="w-full sm:w-auto pill bg-brand-orange text-white text-base px-8 py-4 hover:bg-brand-orangeDark shadow-pop disabled:opacity-50 hover:-translate-y-0.5 transition-all"
          >
            {loading ? (
              <>
                <Loader2 className="w-5 h-5 animate-spin" />
                Pregătim rețetele...
              </>
            ) : (
              <>
                <Sparkles className="w-5 h-5" strokeWidth={2.6} />
                Generează rețete cu AI
              </>
            )}
          </button>
        </motion.section>

        {loading && (
          <div className="mt-10 grid sm:grid-cols-2 lg:grid-cols-3 gap-6" data-testid="loading-skeletons">
            {[0, 1, 2].map((i) => (
              <div key={i} className="card-soft animate-pulse">
                <div className="h-48 bg-brand-line rounded-t-3xl" />
                <div className="p-5 space-y-3">
                  <div className="h-5 bg-brand-line rounded w-3/4" />
                  <div className="h-3 bg-brand-line rounded w-full" />
                  <div className="h-3 bg-brand-line rounded w-2/3" />
                </div>
              </div>
            ))}
          </div>
        )}

        {!loading && recipes.length > 0 && (
          <section className="mt-12">
            <div className="flex items-end justify-between mb-6">
              <div>
                <div className="text-sm uppercase tracking-widest text-brand-orange font-bold">Pasul 2</div>
                <h2 className="text-2xl sm:text-3xl font-display font-bold">Rețetele tale</h2>
              </div>
              <span className="text-sm text-brand-muted">{recipes.length} sugestii</span>
            </div>
            <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-6" data-testid="recipes-grid">
              {recipes.map((r, i) => (
                <RecipeCard
                  key={r.id}
                  recipe={r}
                  index={i}
                  isFavorite={favIds.has(r.id)}
                  onToggleFavorite={toggleFav}
                />
              ))}
            </div>
          </section>
        )}
      </main>

      {scanOpen && (
        <FridgeScan
          onClose={() => setScanOpen(false)}
          onIngredientsDetected={(items) => addMany(items)}
        />
      )}
    </div>
  );
}
