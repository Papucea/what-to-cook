import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Flame, Leaf, Zap, Sprout, Sparkles, Loader2 } from "lucide-react";
import api from "../lib/api";
import { toast } from "sonner";
import { motion } from "framer-motion";

const OPTIONS = [
  { id: "spicy", label: "Mai picant", icon: Flame, color: "bg-red-500" },
  { id: "healthy", label: "Mai sănătos", icon: Leaf, color: "bg-brand-green" },
  { id: "fast", label: "Mai rapid", icon: Zap, color: "bg-brand-yellow", text: "text-brand-ink" },
  { id: "vegan", label: "Vegan", icon: Sprout, color: "bg-emerald-600" },
  { id: "gourmet", label: "Gourmet", icon: Sparkles, color: "bg-brand-ink" },
];

export const RemixButtons = ({ recipeId }) => {
  const [loadingId, setLoadingId] = useState(null);
  const navigate = useNavigate();

  const remix = async (type) => {
    setLoadingId(type);
    try {
      const { data } = await api.post(`/recipes/${recipeId}/remix`, { remix_type: type });
      toast.success("Remix gata! Te ducem la noua versiune.");
      setTimeout(() => navigate(`/recipe/${data.id}`), 400);
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Nu am putut crea remix-ul");
    } finally {
      setLoadingId(null);
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      className="card-soft p-5"
      data-testid="remix-panel"
    >
      <div className="flex items-center gap-2 mb-3">
        <Sparkles className="w-5 h-5 text-brand-orange" strokeWidth={2.6} />
        <h3 className="font-display font-bold text-lg">Remix-ul tău</h3>
      </div>
      <p className="text-sm text-brand-muted mb-4">
        Modifică rețeta cu un click — AI-ul îți face o versiune nouă.
      </p>
      <div className="grid grid-cols-2 sm:grid-cols-5 gap-2">
        {OPTIONS.map((o) => (
          <button
            key={o.id}
            onClick={() => remix(o.id)}
            disabled={loadingId !== null}
            data-testid={`remix-${o.id}`}
            className={`pill justify-center ${o.color} ${o.text || "text-white"} px-3 py-3 hover:opacity-90 disabled:opacity-50 flex-col gap-1 h-auto`}
          >
            {loadingId === o.id ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <o.icon className="w-4 h-4" strokeWidth={2.6} />
            )}
            <span className="text-xs font-bold">{o.label}</span>
          </button>
        ))}
      </div>
    </motion.div>
  );
};
