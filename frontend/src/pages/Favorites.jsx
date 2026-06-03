import { useEffect, useState } from "react";
import { Navbar } from "../components/Navbar";
import { RecipeCard } from "../components/RecipeCard";
import { Heart, Trash2, Share2, X, CheckSquare, Square } from "lucide-react";
import { Link } from "react-router-dom";
import api, { resolveImageUrl } from "../lib/api";
import { toast } from "sonner";
import { motion } from "framer-motion";

export default function Favorites() {
  const [favs, setFavs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectionMode, setSelectionMode] = useState(false);
  const [selected, setSelected] = useState(new Set());
  const [shareModal, setShareModal] = useState(null); // {links: [...]}

  const load = async () => {
    try {
      const { data } = await api.get("/recipes/favorites/list");
      setFavs(data);
    } catch {
      toast.error("Nu am putut încărca favoritele");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const toggleSingle = async (id) => {
    try {
      await api.post(`/recipes/${id}/favorite`);
      setFavs(favs.filter((r) => r.id !== id));
      toast.success("Eliminată din favorite");
    } catch {
      toast.error("Ceva nu a mers bine");
    }
  };

  const toggleSelect = (id) => {
    setSelected((prev) => {
      const n = new Set(prev);
      if (n.has(id)) n.delete(id);
      else n.add(id);
      return n;
    });
  };

  const selectAll = () => {
    if (selected.size === favs.length) setSelected(new Set());
    else setSelected(new Set(favs.map((r) => r.id)));
  };

  const enterSelection = () => {
    setSelectionMode(true);
    setSelected(new Set());
  };

  const exitSelection = () => {
    setSelectionMode(false);
    setSelected(new Set());
  };

  const bulkDelete = async () => {
    if (selected.size === 0) return;
    if (!window.confirm(`Sigur vrei să ștergi ${selected.size} rețete din favorite?`)) return;
    try {
      const ids = Array.from(selected);
      await api.post("/recipes/favorites/bulk-delete", { recipe_ids: ids });
      setFavs(favs.filter((r) => !selected.has(r.id)));
      toast.success(`${ids.length} rețete eliminate`);
      exitSelection();
    } catch {
      toast.error("Nu am putut șterge rețetele");
    }
  };

  const bulkShare = async () => {
    if (selected.size === 0) return;
    try {
      const ids = Array.from(selected);
      const results = await Promise.all(
        ids.map((id) => api.post(`/recipes/${id}/share`).then((r) => ({ id, token: r.data.share_token })))
      );
      const links = results.map((r) => {
        const recipe = favs.find((f) => f.id === r.id);
        return {
          title: recipe?.title || "Rețetă",
          url: `${window.location.origin}/r/${r.token}`,
        };
      });
      setShareModal({ links });
    } catch {
      toast.error("Nu am putut genera linkurile de share");
    }
  };

  const copyAll = () => {
    if (!shareModal) return;
    const text = shareModal.links.map((l) => `${l.title}: ${l.url}`).join("\n");
    navigator.clipboard.writeText(text);
    toast.success("Toate linkurile au fost copiate!");
  };

  return (
    <div className="min-h-screen bg-brand-bg" data-testid="favorites-page">
      <Navbar />
      <main className="max-w-7xl mx-auto px-4 sm:px-6 py-8 sm:py-12">
        <div className="flex items-center gap-3 mb-8 flex-wrap">
          <div className="w-12 h-12 rounded-2xl bg-brand-orange grid place-items-center text-white shadow-pop">
            <Heart className="w-6 h-6" strokeWidth={2.6} fill="white" />
          </div>
          <div className="flex-1">
            <h1 className="text-3xl sm:text-4xl font-display font-bold">Rețete favorite</h1>
            <p className="text-brand-muted">Cele pe care le-ai îndrăgit. Întoarce-te oricând la ele.</p>
          </div>

          {favs.length > 0 && (
            <div className="flex gap-2">
              {!selectionMode ? (
                <button
                  onClick={enterSelection}
                  data-testid="enter-selection-btn"
                  className="pill border-2 border-brand-line hover:border-brand-orange hover:text-brand-orange"
                >
                  <CheckSquare className="w-4 h-4" strokeWidth={2.5} />
                  Selectează
                </button>
              ) : (
                <>
                  <button
                    onClick={selectAll}
                    data-testid="select-all-btn"
                    className="pill border-2 border-brand-line"
                  >
                    {selected.size === favs.length ? <CheckSquare className="w-4 h-4" /> : <Square className="w-4 h-4" />}
                    {selected.size === favs.length ? "Deselectează tot" : "Selectează tot"}
                  </button>
                  <button
                    onClick={bulkShare}
                    disabled={selected.size === 0}
                    data-testid="bulk-share-btn"
                    className="pill bg-brand-blue text-white disabled:opacity-50"
                  >
                    <Share2 className="w-4 h-4" strokeWidth={2.6} />
                    Share ({selected.size})
                  </button>
                  <button
                    onClick={bulkDelete}
                    disabled={selected.size === 0}
                    data-testid="bulk-delete-btn"
                    className="pill bg-red-500 text-white disabled:opacity-50 hover:bg-red-600"
                  >
                    <Trash2 className="w-4 h-4" strokeWidth={2.6} />
                    Șterge ({selected.size})
                  </button>
                  <button
                    onClick={exitSelection}
                    data-testid="exit-selection-btn"
                    className="pill border-2 border-brand-line"
                  >
                    <X className="w-4 h-4" strokeWidth={2.6} />
                  </button>
                </>
              )}
            </div>
          )}
        </div>

        {loading ? (
          <div className="text-brand-muted">Se încarcă...</div>
        ) : favs.length === 0 ? (
          <div className="card-soft p-12 text-center">
            <Heart className="w-12 h-12 text-brand-line mx-auto mb-4" strokeWidth={2.4} />
            <h3 className="font-display font-bold text-xl mb-2">Niciun favorit încă</h3>
            <p className="text-brand-muted mb-6">Salvează rețetele care îți plac apăsând pe inimioară.</p>
            <Link to="/app" className="pill bg-brand-orange text-white inline-flex" data-testid="goto-dashboard">
              Caută rețete
            </Link>
          </div>
        ) : (
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-6">
            {favs.map((r, i) => (
              <div key={r.id} className="relative" data-testid={`fav-wrapper-${r.id}`}>
                {selectionMode && (
                  <button
                    onClick={() => toggleSelect(r.id)}
                    data-testid={`select-${r.id}`}
                    className={`absolute z-10 top-3 left-3 w-10 h-10 rounded-full grid place-items-center transition-all ${
                      selected.has(r.id)
                        ? "bg-brand-orange text-white"
                        : "bg-white/95 text-brand-ink border-2 border-brand-line"
                    }`}
                  >
                    {selected.has(r.id) ? <CheckSquare className="w-5 h-5" strokeWidth={2.6} /> : <Square className="w-5 h-5" strokeWidth={2.6} />}
                  </button>
                )}
                <div
                  className={selectionMode ? "pointer-events-none" : ""}
                  onClick={(e) => {
                    if (selectionMode) {
                      e.preventDefault();
                      e.stopPropagation();
                    }
                  }}
                >
                  <RecipeCard recipe={r} index={i} isFavorite onToggleFavorite={selectionMode ? null : toggleSingle} />
                </div>
                {selectionMode && (
                  <button
                    onClick={() => toggleSelect(r.id)}
                    className="absolute inset-0 z-0 bg-transparent"
                    aria-label="select"
                  />
                )}
              </div>
            ))}
          </div>
        )}
      </main>

      {/* Share modal */}
      {shareModal && (
        <div
          className="fixed inset-0 bg-brand-ink/60 backdrop-blur-sm z-50 grid place-items-center p-4"
          onClick={() => setShareModal(null)}
          data-testid="share-modal"
        >
          <motion.div
            initial={{ scale: 0.9, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            onClick={(e) => e.stopPropagation()}
            className="bg-white rounded-3xl p-6 sm:p-8 max-w-lg w-full"
          >
            <div className="flex items-center justify-between mb-4">
              <h3 className="font-display font-bold text-xl">Linkuri publice</h3>
              <button onClick={() => setShareModal(null)} data-testid="close-share-modal" className="text-brand-muted hover:text-brand-ink">
                <X className="w-5 h-5" />
              </button>
            </div>
            <div className="space-y-3 max-h-80 overflow-y-auto">
              {shareModal.links.map((l) => (
                <div key={l.url} className="p-3 rounded-2xl border border-brand-line">
                  <div className="font-bold text-sm mb-1">{l.title}</div>
                  <div className="flex gap-2">
                    <input
                      readOnly
                      value={l.url}
                      className="flex-1 px-3 py-2 rounded-full border border-brand-line bg-brand-bg text-xs"
                    />
                    <button
                      onClick={() => {
                        navigator.clipboard.writeText(l.url);
                        toast.success("Link copiat");
                      }}
                      className="pill bg-brand-orange text-white text-xs px-3"
                    >
                      Copiază
                    </button>
                  </div>
                </div>
              ))}
            </div>
            <button onClick={copyAll} data-testid="copy-all-links" className="mt-4 w-full pill justify-center bg-brand-ink text-white">
              Copiază toate linkurile
            </button>
          </motion.div>
        </div>
      )}
    </div>
  );
}
