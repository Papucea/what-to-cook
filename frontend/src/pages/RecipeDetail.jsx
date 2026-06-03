import { useEffect, useState } from "react";
import { useParams, Link } from "react-router-dom";
import { Navbar } from "../components/Navbar";
import {
  Clock, Flame, Users, Heart, ArrowLeft, ChefHat, Check, Share2, X,
  Minus, Plus, ShoppingCart, Play,
} from "lucide-react";
import { motion } from "framer-motion";
import api, { resolveImageUrl, BACKEND } from "../lib/api";
import { toast } from "sonner";
import { ChefChat } from "../components/ChefChat";
import { RemixButtons } from "../components/RemixButtons";
import { ShoppingList } from "../components/ShoppingList";
import { burstConfetti } from "../lib/confetti";

export default function RecipeDetail() {
  const { id } = useParams();
  const [recipe, setRecipe] = useState(null);
  const [loading, setLoading] = useState(true);
  const [doneSteps, setDoneSteps] = useState(new Set());
  const [shareLink, setShareLink] = useState(null);
  const [shopOpen, setShopOpen] = useState(false);
  const [servingsMultiplier, setServingsMultiplier] = useState(1);

  useEffect(() => {
    (async () => {
      try {
        const { data } = await api.get(`/recipes/${id}`);
        setRecipe(data);
      } catch {
        toast.error("Rețeta nu a fost găsită");
      } finally {
        setLoading(false);
      }
    })();
  }, [id]);

  const toggleFav = async () => {
    try {
      const { data } = await api.post(`/recipes/${id}/favorite`);
      setRecipe({ ...recipe, is_favorite: data.is_favorite });
      if (data.is_favorite) burstConfetti("default");
      toast.success(data.is_favorite ? "Adăugată la favorite" : "Eliminată din favorite");
    } catch {
      toast.error("Ceva nu a mers bine");
    }
  };

  const share = async () => {
    try {
      const { data } = await api.post(`/recipes/${id}/share`);
      const url = `${window.location.origin}/r/${data.share_token}`;
      const ogUrl = `${BACKEND}/api/share/${data.share_token}`;
      setShareLink({ url, ogUrl, token: data.share_token });
      navigator.clipboard.writeText(url).catch(() => {});
      burstConfetti("default");
      toast.success("Link copiat!");
    } catch {
      toast.error("Nu am putut genera linkul");
    }
  };

  const toggleStep = (idx) => {
    setDoneSteps((prev) => {
      const n = new Set(prev);
      if (n.has(idx)) n.delete(idx);
      else n.add(idx);
      return n;
    });
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-brand-bg">
        <Navbar />
        <div className="text-center py-20 text-brand-muted">Se încarcă rețeta...</div>
      </div>
    );
  }
  if (!recipe) {
    return (
      <div className="min-h-screen bg-brand-bg">
        <Navbar />
        <div className="text-center py-20">
          <p className="text-brand-muted mb-4">Nu am găsit această rețetă.</p>
          <Link to="/app" className="pill bg-brand-orange text-white inline-flex">Înapoi la bucătărie</Link>
        </div>
      </div>
    );
  }

  const baseServ = recipe.servings || 2;
  const currServ = Math.max(1, Math.round(baseServ * servingsMultiplier));
  const adjustedCal = Math.round((recipe.calories_per_serving || 0));

  return (
    <div className="min-h-screen bg-brand-bg" data-testid="recipe-detail-page">
      <Navbar />

      <main className="max-w-5xl mx-auto px-4 sm:px-6 py-8">
        <div className="flex items-center justify-between flex-wrap gap-2 mb-6">
          <Link to="/app" className="pill border-2 border-brand-line" data-testid="back-link">
            <ArrowLeft className="w-4 h-4" strokeWidth={2.6} /> Înapoi
          </Link>
          <div className="flex flex-wrap gap-2">
            <button onClick={() => setShopOpen(true)} data-testid="shop-list-btn" className="pill border-2 border-brand-line hover:border-brand-orange">
              <ShoppingCart className="w-4 h-4" strokeWidth={2.6} /> Listă cumpărături
            </button>
            <button onClick={share} data-testid="share-btn" className="pill bg-brand-blue text-white hover:bg-blue-700">
              <Share2 className="w-4 h-4" strokeWidth={2.6} /> Distribuie
            </button>
            <Link to={`/cook/${id}`} data-testid="start-cooking-btn" className="pill bg-brand-orange text-white shadow-pop">
              <Play className="w-4 h-4" strokeWidth={2.6} fill="white" /> Începe să gătești
            </Link>
          </div>
        </div>

        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          className="relative rounded-[36px] overflow-hidden card-soft mb-8"
        >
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
            <button
              onClick={toggleFav}
              data-testid="detail-fav-btn"
              className={`absolute top-5 right-5 w-12 h-12 rounded-full grid place-items-center ${
                recipe.is_favorite ? "bg-brand-orange text-white" : "bg-white text-brand-ink hover:text-brand-orange"
              }`}
            >
              <Heart className="w-6 h-6" strokeWidth={2.5} fill={recipe.is_favorite ? "white" : "none"} />
            </button>
            <div className="absolute bottom-6 left-6 right-6 text-white">
              <span className="pill bg-brand-yellow text-brand-ink text-xs font-bold mb-3">
                {recipe.match_percentage}% potrivit cu ce ai
              </span>
              <h1 className="text-3xl sm:text-5xl font-display font-bold leading-tight mb-2">{recipe.title}</h1>
              <p className="text-white/80 max-w-2xl">{recipe.description}</p>
            </div>
          </div>
        </motion.div>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 mb-6">
          {[
            { icon: Clock, label: "Timp", value: `${recipe.cooking_time_minutes} min` },
            { icon: Flame, label: "Calorii/porție", value: `${adjustedCal}` },
            { icon: Users, label: "Porții", value: currServ, slider: true },
            { icon: ChefHat, label: "Dificultate", value: recipe.difficulty },
          ].map((m) => (
            <div key={m.label} className="card-soft p-4 text-center">
              <m.icon className="w-5 h-5 text-brand-orange mx-auto mb-1" strokeWidth={2.6} />
              <div className="text-xs uppercase text-brand-muted tracking-wider">{m.label}</div>
              {m.slider ? (
                <div className="flex items-center gap-2 justify-center mt-1">
                  <button
                    onClick={() => setServingsMultiplier(Math.max(0.5, servingsMultiplier - 0.5))}
                    data-testid="servings-minus"
                    className="w-6 h-6 rounded-full bg-brand-line grid place-items-center text-xs"
                  >
                    <Minus className="w-3 h-3" />
                  </button>
                  <div className="font-display font-bold text-lg w-6">{currServ}</div>
                  <button
                    onClick={() => setServingsMultiplier(Math.min(4, servingsMultiplier + 0.5))}
                    data-testid="servings-plus"
                    className="w-6 h-6 rounded-full bg-brand-line grid place-items-center text-xs"
                  >
                    <Plus className="w-3 h-3" />
                  </button>
                </div>
              ) : (
                <div className="font-display font-bold text-lg capitalize">{m.value}</div>
              )}
            </div>
          ))}
        </div>

        {recipe.nutrition_note && (
          <div className="card-soft p-5 mb-8 bg-brand-yellow/10 border-brand-yellow/40" data-testid="nutrition-note">
            <div className="text-xs uppercase tracking-widest text-brand-orangeDark font-bold mb-1">Notă nutrițională</div>
            <p className="text-brand-ink">{recipe.nutrition_note}</p>
          </div>
        )}

        <div className="mb-8">
          <RemixButtons recipeId={id} />
        </div>

        <div className="grid md:grid-cols-5 gap-6">
          <aside className="md:col-span-2 card-soft p-6 h-fit sticky top-24">
            <h3 className="font-display font-bold text-xl mb-4">Ingrediente (pt {currServ} porții)</h3>
            {recipe.ingredients_used?.length > 0 && (
              <>
                <div className="text-xs uppercase tracking-widest text-brand-greenDark mb-2">Din ce ai în casă</div>
                <ul className="space-y-2 mb-4" data-testid="ingredients-used">
                  {recipe.ingredients_used.map((i) => (
                    <li key={i} className="flex items-center gap-2 text-sm">
                      <span className="w-2 h-2 rounded-full bg-brand-green" />{i}
                    </li>
                  ))}
                </ul>
              </>
            )}
            {recipe.ingredients_extra?.length > 0 && (
              <>
                <div className="text-xs uppercase tracking-widest text-brand-muted mb-2">În plus (din cămară)</div>
                <ul className="space-y-2" data-testid="ingredients-extra">
                  {recipe.ingredients_extra.map((i) => (
                    <li key={i} className="flex items-center gap-2 text-sm text-brand-muted">
                      <span className="w-2 h-2 rounded-full bg-brand-line" />{i}
                    </li>
                  ))}
                </ul>
              </>
            )}
            {recipe.tags?.length > 0 && (
              <div className="mt-5 pt-5 border-t border-brand-line flex flex-wrap gap-2">
                {recipe.tags.map((t) => (
                  <span key={t} className="pill bg-brand-yellow/20 text-brand-ink text-xs">#{t}</span>
                ))}
              </div>
            )}
          </aside>

          <div className="md:col-span-3">
            <h3 className="font-display font-bold text-xl mb-4">Pas cu pas</h3>
            <ol className="space-y-4" data-testid="recipe-steps">
              {recipe.steps?.map((step, idx) => {
                const done = doneSteps.has(idx);
                return (
                  <motion.li
                    key={idx}
                    initial={{ opacity: 0, x: -10 }}
                    animate={{ opacity: 1, x: 0 }}
                    transition={{ delay: idx * 0.05 }}
                    className={`card-soft p-5 flex gap-4 cursor-pointer transition-all ${done ? "opacity-60" : ""}`}
                    onClick={() => toggleStep(idx)}
                    data-testid={`step-${idx}`}
                  >
                    <div
                      className={`shrink-0 w-10 h-10 rounded-2xl grid place-items-center font-display font-bold ${
                        done ? "bg-brand-green text-white" : "bg-brand-orange text-white"
                      }`}
                    >
                      {done ? <Check className="w-5 h-5" strokeWidth={3} /> : idx + 1}
                    </div>
                    <p className={`pt-1 leading-relaxed ${done ? "line-through text-brand-muted" : ""}`}>{step}</p>
                  </motion.li>
                );
              })}
            </ol>
          </div>
        </div>
      </main>

      <ChefChat recipeId={id} />

      {shopOpen && (
        <ShoppingList
          items={recipe.ingredients_extra || []}
          title={recipe.title}
          onClose={() => setShopOpen(false)}
        />
      )}

      {shareLink && (
        <div className="fixed inset-0 bg-brand-ink/60 backdrop-blur-sm z-50 grid place-items-center p-4" onClick={() => setShareLink(null)}>
          <motion.div
            initial={{ scale: 0.9, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            onClick={(e) => e.stopPropagation()}
            className="bg-[var(--brand-card)] rounded-3xl p-6 sm:p-8 max-w-md w-full"
            data-testid="share-link-modal"
          >
            <div className="flex items-center justify-between mb-4">
              <h3 className="font-display font-bold text-xl">Distribuie rețeta</h3>
              <button onClick={() => setShareLink(null)} className="text-brand-muted">
                <X className="w-5 h-5" />
              </button>
            </div>
            <p className="text-sm text-brand-muted mb-3">Link pentru prieteni (preview cu poză apare pe WhatsApp):</p>
            <div className="flex gap-2 mb-3">
              <input
                readOnly
                value={shareLink.ogUrl}
                className="flex-1 px-4 py-3 rounded-full border-2 border-brand-line bg-brand-bg text-xs"
                data-testid="share-link-input"
              />
              <button
                onClick={() => { navigator.clipboard.writeText(shareLink.ogUrl); toast.success("Copiat!"); }}
                className="pill bg-brand-orange text-white"
              >
                Copiază
              </button>
            </div>
            <a
              href={`${BACKEND}/api/recipes/${id}/share-card.jpg`}
              download={`cookitup-${id}.jpg`}
              target="_blank"
              rel="noopener noreferrer"
              data-testid="download-share-card"
              className="block w-full pill justify-center bg-brand-ink text-white mb-3"
            >
              📲 Descarcă pentru Instagram Story
            </a>
            <a
              href={`https://wa.me/?text=${encodeURIComponent(`Vezi rețeta asta — ${recipe.title}: ${shareLink.ogUrl}`)}`}
              target="_blank"
              rel="noopener noreferrer"
              data-testid="share-whatsapp"
              className="block w-full pill justify-center bg-green-500 text-white"
            >
              <Share2 className="w-4 h-4" strokeWidth={2.6} /> Trimite pe WhatsApp
            </a>
          </motion.div>
        </div>
      )}
    </div>
  );
}
