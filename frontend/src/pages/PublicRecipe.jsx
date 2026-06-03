import { useEffect, useState } from "react";
import { useParams, Link } from "react-router-dom";
import axios from "axios";
import { Clock, Flame, Users, ChefHat, Check, ArrowRight } from "lucide-react";
import { motion } from "framer-motion";
import { API, resolveImageUrl } from "../lib/api";

export default function PublicRecipe() {
  const { token } = useParams();
  const [recipe, setRecipe] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const [doneSteps, setDoneSteps] = useState(new Set());

  useEffect(() => {
    (async () => {
      try {
        const { data } = await axios.get(`${API}/public/recipes/${token}`);
        setRecipe(data);
      } catch {
        setError(true);
      } finally {
        setLoading(false);
      }
    })();
  }, [token]);

  const toggleStep = (idx) => {
    setDoneSteps((prev) => {
      const n = new Set(prev);
      if (n.has(idx)) n.delete(idx);
      else n.add(idx);
      return n;
    });
  };

  if (loading) {
    return <div className="min-h-screen grid place-items-center text-brand-muted">Se încarcă rețeta...</div>;
  }
  if (error || !recipe) {
    return (
      <div className="min-h-screen grid place-items-center p-6 text-center">
        <div>
          <h1 className="text-2xl font-display font-bold mb-2">Rețeta nu mai este disponibilă</h1>
          <p className="text-brand-muted mb-6">Linkul poate să fi expirat sau autorul l-a oprit.</p>
          <Link to="/" className="pill bg-brand-orange text-white inline-flex">Pagina principală</Link>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-brand-bg" data-testid="public-recipe-page">
      <header className="bg-white border-b border-brand-line sticky top-0 z-30 backdrop-blur-md">
        <div className="max-w-5xl mx-auto px-4 sm:px-6 py-4 flex items-center justify-between">
          <Link to="/" className="flex items-center gap-2">
            <div className="w-9 h-9 rounded-2xl bg-brand-orange grid place-items-center text-white shadow-pop">
              <ChefHat strokeWidth={2.6} className="w-4 h-4" />
            </div>
            <span className="font-display font-bold text-lg">Cook It Up</span>
          </Link>
          <Link
            to="/register"
            data-testid="public-cta-register"
            className="pill bg-brand-orange text-white shadow-pop hover:bg-brand-orangeDark"
          >
            Vreau și eu rețete
            <ArrowRight className="w-4 h-4" strokeWidth={2.6} />
          </Link>
        </div>
      </header>

      <main className="max-w-5xl mx-auto px-4 sm:px-6 py-8">
        <div className="text-xs uppercase tracking-widest text-brand-muted mb-4">Rețetă distribuită · doar pentru citire</div>

        <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} className="relative rounded-[36px] overflow-hidden card-soft mb-8">
          <div className="h-72 sm:h-96 relative">
            <img
              src={resolveImageUrl(recipe.image_url)}
              alt={recipe.title}
              className="w-full h-full object-cover"
              onError={(e) => {
                const fb = recipe.image_fallback_url;
                if (fb && e.currentTarget.src !== fb) e.currentTarget.src = fb;
              }}
            />
            <div className="absolute inset-0 bg-gradient-to-t from-brand-ink/80 via-brand-ink/20 to-transparent" />
            <div className="absolute bottom-6 left-6 right-6 text-white">
              <span className="pill bg-brand-yellow text-brand-ink text-xs font-bold mb-3">
                {recipe.match_percentage}% potrivit
              </span>
              <h1 className="text-3xl sm:text-5xl font-display font-bold leading-tight mb-2">{recipe.title}</h1>
              <p className="text-white/80 max-w-2xl">{recipe.description}</p>
            </div>
          </div>
        </motion.div>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 mb-10">
          {[
            { icon: Clock, label: "Timp", value: `${recipe.cooking_time_minutes} min` },
            { icon: Flame, label: "Calorii/porție", value: `${recipe.calories_per_serving}` },
            { icon: Users, label: "Porții", value: recipe.servings },
            { icon: ChefHat, label: "Dificultate", value: recipe.difficulty },
          ].map((m) => (
            <div key={m.label} className="card-soft p-4 text-center">
              <m.icon className="w-5 h-5 text-brand-orange mx-auto mb-1" strokeWidth={2.6} />
              <div className="text-xs uppercase text-brand-muted tracking-wider">{m.label}</div>
              <div className="font-display font-bold text-lg capitalize">{m.value}</div>
            </div>
          ))}
        </div>

        <div className="grid md:grid-cols-5 gap-6">
          <aside className="md:col-span-2 card-soft p-6 h-fit md:sticky md:top-24">
            <h3 className="font-display font-bold text-xl mb-4">Ingrediente</h3>
            {recipe.ingredients_used?.length > 0 && (
              <ul className="space-y-2 mb-4">
                {recipe.ingredients_used.map((i) => (
                  <li key={i} className="flex items-center gap-2 text-sm">
                    <span className="w-2 h-2 rounded-full bg-brand-green" />{i}
                  </li>
                ))}
              </ul>
            )}
            {recipe.ingredients_extra?.length > 0 && (
              <ul className="space-y-2">
                {recipe.ingredients_extra.map((i) => (
                  <li key={i} className="flex items-center gap-2 text-sm text-brand-muted">
                    <span className="w-2 h-2 rounded-full bg-brand-line" />{i}
                  </li>
                ))}
              </ul>
            )}
          </aside>
          <div className="md:col-span-3">
            <h3 className="font-display font-bold text-xl mb-4">Pas cu pas</h3>
            <ol className="space-y-4">
              {recipe.steps?.map((step, idx) => {
                const done = doneSteps.has(idx);
                return (
                  <li
                    key={idx}
                    className={`card-soft p-5 flex gap-4 cursor-pointer ${done ? "opacity-60" : ""}`}
                    onClick={() => toggleStep(idx)}
                  >
                    <div className={`shrink-0 w-10 h-10 rounded-2xl grid place-items-center font-display font-bold ${done ? "bg-brand-green text-white" : "bg-brand-orange text-white"}`}>
                      {done ? <Check className="w-5 h-5" strokeWidth={3} /> : idx + 1}
                    </div>
                    <p className={`pt-1 leading-relaxed ${done ? "line-through text-brand-muted" : ""}`}>{step}</p>
                  </li>
                );
              })}
            </ol>
          </div>
        </div>

        <div className="mt-12 card-soft p-8 text-center">
          <h3 className="font-display font-bold text-2xl mb-2">Vrei și tu rețete personalizate?</h3>
          <p className="text-brand-muted mb-4">Spune-ne ce ai în frigider, primești 3 rețete în mai puțin de un minut.</p>
          <Link to="/register" className="pill bg-brand-orange text-white inline-flex shadow-pop">
            Începe gratuit <ArrowRight className="w-4 h-4" strokeWidth={2.6} />
          </Link>
        </div>
      </main>
    </div>
  );
}
