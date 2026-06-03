import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Navbar } from "../components/Navbar";
import { Compass, Clock, Flame, Users } from "lucide-react";
import { motion } from "framer-motion";
import axios from "axios";
import { API, resolveImageUrl } from "../lib/api";

export default function Explore() {
  const [recipes, setRecipes] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        const { data } = await axios.get(`${API}/public/explore`);
        setRecipes(data || []);
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  return (
    <div className="min-h-screen bg-brand-bg" data-testid="explore-page">
      <Navbar />
      <main className="max-w-7xl mx-auto px-4 sm:px-6 py-8 sm:py-12">
        <div className="flex items-center gap-3 mb-8">
          <div className="w-12 h-12 rounded-2xl bg-brand-blue grid place-items-center text-white shadow-pop">
            <Compass className="w-6 h-6" strokeWidth={2.6} />
          </div>
          <div>
            <h1 className="text-3xl sm:text-4xl font-display font-bold">Descoperă</h1>
            <p className="text-brand-muted">Rețete distribuite de comunitate. Inspiră-te!</p>
          </div>
        </div>

        {loading ? (
          <div className="text-brand-muted">Se încarcă...</div>
        ) : recipes.length === 0 ? (
          <div className="card-soft p-12 text-center">
            <Compass className="w-12 h-12 text-brand-line mx-auto mb-4" strokeWidth={2.4} />
            <h3 className="font-display font-bold text-xl mb-2">Nimic public încă</h3>
            <p className="text-brand-muted">Fii primul care distribuie o rețetă!</p>
          </div>
        ) : (
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-5">
            {recipes.map((r, i) => (
              <motion.a
                key={r.id}
                href={`/r/${r.share_token}`}
                initial={{ opacity: 0, y: 16 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: i * 0.04 }}
                data-testid={`explore-card-${r.id}`}
                className="card-soft overflow-hidden hover:-translate-y-1 hover:shadow-pop transition-all"
              >
                <div className="relative h-44 overflow-hidden">
                  <img
                    src={resolveImageUrl(r.image_url)}
                    alt={r.title}
                    className="w-full h-full object-cover"
                    onError={(e) => { if (r.image_fallback_url) e.currentTarget.src = r.image_fallback_url; }}
                  />
                  <span className="absolute top-3 left-3 pill bg-white/90 text-brand-ink text-xs">
                    <span className="text-brand-green font-bold">{r.match_percentage}%</span>
                  </span>
                </div>
                <div className="p-4">
                  <h3 className="font-display font-bold text-base mb-1 line-clamp-1">{r.title}</h3>
                  <p className="text-xs text-brand-muted line-clamp-2 mb-3">{r.description}</p>
                  <div className="flex items-center gap-3 text-xs text-brand-muted">
                    <span className="flex items-center gap-1"><Clock className="w-3 h-3" /> {r.cooking_time_minutes}m</span>
                    <span className="flex items-center gap-1"><Flame className="w-3 h-3" /> {r.calories_per_serving}</span>
                    <span className="flex items-center gap-1"><Users className="w-3 h-3" /> {r.servings}</span>
                  </div>
                </div>
              </motion.a>
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
