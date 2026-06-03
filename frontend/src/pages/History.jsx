import { Link } from "react-router-dom";
import { Navbar } from "../components/Navbar";
import { History as HistoryIcon, Clock } from "lucide-react";
import api, { resolveImageUrl } from "../lib/api";
import { motion } from "framer-motion";
import { useEffect, useState } from "react";

export default function History() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        const { data } = await api.get("/recipes/history/list");
        setItems(data);
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  const fmtDate = (iso) => {
    try {
      const d = new Date(iso);
      return d.toLocaleDateString("ro-RO", { day: "numeric", month: "long", year: "numeric", hour: "2-digit", minute: "2-digit" });
    } catch {
      return iso;
    }
  };

  return (
    <div className="min-h-screen bg-brand-bg" data-testid="history-page">
      <Navbar />
      <main className="max-w-5xl mx-auto px-4 sm:px-6 py-8 sm:py-12">
        <div className="flex items-center gap-3 mb-8">
          <div className="w-12 h-12 rounded-2xl bg-brand-blue grid place-items-center text-white shadow-pop">
            <HistoryIcon className="w-6 h-6" strokeWidth={2.6} />
          </div>
          <div>
            <h1 className="text-3xl sm:text-4xl font-display font-bold">Istoric generări</h1>
            <p className="text-brand-muted">Tot ce ai gătit (sau urmează să gătești) la noi.</p>
          </div>
        </div>

        {loading ? (
          <div className="text-brand-muted">Se încarcă...</div>
        ) : items.length === 0 ? (
          <div className="card-soft p-12 text-center">
            <HistoryIcon className="w-12 h-12 text-brand-line mx-auto mb-4" strokeWidth={2.4} />
            <h3 className="font-display font-bold text-xl mb-2">Nimic în istoric</h3>
            <p className="text-brand-muted mb-6">Generează prima ta rețetă acum.</p>
            <Link to="/app" className="pill bg-brand-orange text-white inline-flex" data-testid="empty-goto">
              Mergi la bucătărie
            </Link>
          </div>
        ) : (
          <div className="space-y-4">
            {items.map((it, idx) => (
              <motion.div
                key={it.id}
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: idx * 0.04 }}
                className="card-soft p-6"
                data-testid={`history-item-${idx}`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                  <div className="flex flex-wrap gap-2">
                    {it.ingredients.map((i) => (
                      <span key={i} className="pill bg-brand-green/15 text-brand-greenDark text-xs">
                        {i}
                      </span>
                    ))}
                  </div>
                  <span className="text-xs text-brand-muted flex items-center gap-1">
                    <Clock className="w-3 h-3" /> {fmtDate(it.created_at)}
                  </span>
                </div>

                {it.craving && (
                  <div className="text-sm text-brand-muted mb-3">
                    Poftă: <b className="text-brand-ink">{it.craving}</b>
                  </div>
                )}

                <div className="grid sm:grid-cols-3 gap-3">
                  {it.recipes?.map((r) => (
                    <Link
                      to={`/recipe/${r.id}`}
                      key={r.id}
                      data-testid={`history-recipe-${r.id}`}
                      className="flex items-center gap-3 p-2 rounded-2xl hover:bg-brand-line/40 transition-colors"
                    >
                      <img
                        src={resolveImageUrl(r.image_url)}
                        alt={r.title}
                        className="w-14 h-14 rounded-xl object-cover"
                        onError={(e) => {
                          const fb = r.image_fallback_url;
                          if (fb && e.currentTarget.src !== fb) {
                            e.currentTarget.src = fb;
                          }
                        }}
                      />
                      <div className="min-w-0">
                        <div className="font-display font-bold text-sm line-clamp-1">{r.title}</div>
                        <div className="text-xs text-brand-muted">
                          {r.cooking_time_minutes} min · {r.match_percentage}% potrivit
                        </div>
                      </div>
                    </Link>
                  ))}
                </div>
              </motion.div>
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
