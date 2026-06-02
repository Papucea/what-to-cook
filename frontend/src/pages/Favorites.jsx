import { useEffect, useState } from "react";
import { Navbar } from "../components/Navbar";
import { RecipeCard } from "../components/RecipeCard";
import { Heart } from "lucide-react";
import { Link } from "react-router-dom";
import api from "../lib/api";
import { toast } from "sonner";

export default function Favorites() {
  const [favs, setFavs] = useState([]);
  const [loading, setLoading] = useState(true);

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

  const toggle = async (id) => {
    try {
      await api.post(`/recipes/${id}/favorite`);
      setFavs(favs.filter((r) => r.id !== id));
      toast.success("Eliminată din favorite");
    } catch {
      toast.error("Ceva nu a mers bine");
    }
  };

  return (
    <div className="min-h-screen bg-brand-bg" data-testid="favorites-page">
      <Navbar />
      <main className="max-w-7xl mx-auto px-4 sm:px-6 py-8 sm:py-12">
        <div className="flex items-center gap-3 mb-8">
          <div className="w-12 h-12 rounded-2xl bg-brand-orange grid place-items-center text-white shadow-pop">
            <Heart className="w-6 h-6" strokeWidth={2.6} fill="white" />
          </div>
          <div>
            <h1 className="text-3xl sm:text-4xl font-display font-bold">Rețete favorite</h1>
            <p className="text-brand-muted">Cele pe care le-ai îndrăgit. Întoarce-te oricând la ele.</p>
          </div>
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
              <RecipeCard key={r.id} recipe={r} index={i} isFavorite onToggleFavorite={toggle} />
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
