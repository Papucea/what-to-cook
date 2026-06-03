import { useState } from "react";
import { ShoppingCart, X, Check, Copy, Share2 } from "lucide-react";
import { toast } from "sonner";
import { motion } from "framer-motion";

export const ShoppingList = ({ items, title, onClose }) => {
  const [checked, setChecked] = useState(new Set());

  const toggle = (i) => {
    setChecked((prev) => {
      const n = new Set(prev);
      if (n.has(i)) n.delete(i);
      else n.add(i);
      return n;
    });
  };

  const shareText = `🛒 Listă cumpărături — ${title}\n\n` + items.map((i) => `☐ ${i}`).join("\n");

  const copy = () => {
    navigator.clipboard.writeText(shareText);
    toast.success("Lista a fost copiată");
  };

  const shareWhatsApp = () => {
    const url = `https://wa.me/?text=${encodeURIComponent(shareText)}`;
    window.open(url, "_blank");
  };

  return (
    <div
      className="fixed inset-0 bg-brand-ink/60 backdrop-blur-sm z-50 grid place-items-center p-4"
      onClick={onClose}
      data-testid="shopping-list-modal"
    >
      <motion.div
        initial={{ scale: 0.9, opacity: 0 }}
        animate={{ scale: 1, opacity: 1 }}
        onClick={(e) => e.stopPropagation()}
        className="bg-white rounded-3xl p-6 sm:p-8 max-w-md w-full"
      >
        <div className="flex items-center justify-between mb-4">
          <h3 className="font-display font-bold text-xl flex items-center gap-2">
            <ShoppingCart className="w-5 h-5 text-brand-orange" strokeWidth={2.6} />
            Listă cumpărături
          </h3>
          <button onClick={onClose} data-testid="close-shop-list" className="text-brand-muted hover:text-brand-ink">
            <X className="w-5 h-5" />
          </button>
        </div>
        <p className="text-sm text-brand-muted mb-4">{title}</p>

        {items.length === 0 ? (
          <p className="text-brand-muted text-center py-8">Nu ai nevoie de nimic în plus pentru rețeta asta! 🎉</p>
        ) : (
          <ul className="space-y-2 mb-5">
            {items.map((it, i) => (
              <li
                key={i}
                onClick={() => toggle(i)}
                data-testid={`shop-item-${i}`}
                className={`flex items-center gap-3 p-3 rounded-2xl border-2 cursor-pointer transition-all ${
                  checked.has(i) ? "border-brand-green bg-brand-green/10" : "border-brand-line"
                }`}
              >
                <div
                  className={`w-6 h-6 rounded-md border-2 grid place-items-center ${
                    checked.has(i) ? "bg-brand-green border-brand-green text-white" : "border-brand-line"
                  }`}
                >
                  {checked.has(i) && <Check className="w-4 h-4" strokeWidth={3} />}
                </div>
                <span className={checked.has(i) ? "line-through text-brand-muted" : ""}>{it}</span>
              </li>
            ))}
          </ul>
        )}

        {items.length > 0 && (
          <div className="grid grid-cols-2 gap-2">
            <button onClick={copy} data-testid="shop-copy" className="pill justify-center border-2 border-brand-line">
              <Copy className="w-4 h-4" strokeWidth={2.6} /> Copiază
            </button>
            <button onClick={shareWhatsApp} data-testid="shop-whatsapp" className="pill justify-center bg-green-500 text-white">
              <Share2 className="w-4 h-4" strokeWidth={2.6} /> WhatsApp
            </button>
          </div>
        )}
      </motion.div>
    </div>
  );
};
