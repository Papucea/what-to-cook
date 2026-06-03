import { useEffect, useRef, useState } from "react";
import { Send, Loader2, MessageCircle, X } from "lucide-react";
import api from "../lib/api";
import { motion, AnimatePresence } from "framer-motion";

const SUGGESTED = [
  "Pot înlocui untul cu ulei?",
  "Cât rezistă în frigider?",
  "Ce vin merge cu asta?",
  "Pot face fără glutene?",
];

export const ChefChat = ({ recipeId }) => {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const scrollRef = useRef(null);

  useEffect(() => {
    if (!open) return;
    (async () => {
      try {
        const { data } = await api.get(`/recipes/${recipeId}/chat`);
        setMessages(data || []);
      } catch (_) {}
    })();
  }, [open, recipeId]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, loading]);

  const send = async (text) => {
    const t = (text || input).trim();
    if (!t || loading) return;
    setInput("");
    setMessages((prev) => [...prev, { role: "user", content: t }]);
    setLoading(true);
    try {
      const { data } = await api.post(`/recipes/${recipeId}/chat`, { message: t });
      setMessages((prev) => [...prev, { role: "assistant", content: data.content }]);
    } catch (e) {
      setMessages((prev) => [...prev, { role: "assistant", content: "Nu pot răspunde acum. Mai încearcă." }]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <>
      {/* trigger button */}
      <button
        onClick={() => setOpen(true)}
        data-testid="chef-chat-trigger"
        className="fixed bottom-24 right-6 z-50 w-14 h-14 rounded-full bg-brand-orange text-white shadow-pop hover:bg-brand-orangeDark grid place-items-center"
        title="Întreabă Chef AI"
      >
        <MessageCircle className="w-6 h-6" strokeWidth={2.6} />
      </button>

      <AnimatePresence>
        {open && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-40 bg-brand-ink/40 backdrop-blur-sm sm:bg-transparent sm:backdrop-blur-0 sm:pointer-events-none"
            onClick={() => setOpen(false)}
          >
            <motion.div
              initial={{ y: 400, opacity: 0 }}
              animate={{ y: 0, opacity: 1 }}
              exit={{ y: 400, opacity: 0 }}
              transition={{ type: "spring", stiffness: 220, damping: 26 }}
              onClick={(e) => e.stopPropagation()}
              className="fixed bottom-0 right-0 sm:bottom-6 sm:right-6 w-full sm:w-96 h-[80vh] sm:h-[600px] sm:rounded-3xl bg-white shadow-pop flex flex-col pointer-events-auto"
              data-testid="chef-chat-panel"
            >
              <div className="p-4 border-b border-brand-line flex items-center justify-between">
                <div>
                  <div className="font-display font-bold text-lg flex items-center gap-2">
                    👨‍🍳 Chef AI
                  </div>
                  <div className="text-xs text-brand-muted">Întreabă-mă orice despre rețetă</div>
                </div>
                <button onClick={() => setOpen(false)} data-testid="chef-chat-close" className="text-brand-muted hover:text-brand-ink">
                  <X className="w-5 h-5" />
                </button>
              </div>
              <div ref={scrollRef} className="flex-1 overflow-y-auto p-4 space-y-3">
                {messages.length === 0 && (
                  <div className="space-y-3">
                    <div className="text-sm text-brand-muted">Hai să discutăm! Câteva idei:</div>
                    {SUGGESTED.map((s) => (
                      <button
                        key={s}
                        onClick={() => send(s)}
                        data-testid={`chat-suggest-${s.slice(0, 10)}`}
                        className="block w-full text-left p-3 rounded-2xl border-2 border-brand-line hover:border-brand-orange hover:bg-brand-orange/5 text-sm"
                      >
                        {s}
                      </button>
                    ))}
                  </div>
                )}
                {messages.map((m, i) => (
                  <div
                    key={i}
                    className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}
                    data-testid={`chat-msg-${i}`}
                  >
                    <div
                      className={`max-w-[85%] px-4 py-2 rounded-2xl text-sm ${
                        m.role === "user" ? "bg-brand-orange text-white" : "bg-brand-line/60 text-brand-ink"
                      }`}
                    >
                      {m.content}
                    </div>
                  </div>
                ))}
                {loading && (
                  <div className="flex justify-start">
                    <div className="bg-brand-line/60 px-4 py-2 rounded-2xl text-sm flex items-center gap-2">
                      <Loader2 className="w-4 h-4 animate-spin" /> scrie...
                    </div>
                  </div>
                )}
              </div>
              <div className="p-3 border-t border-brand-line flex gap-2">
                <input
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && send()}
                  placeholder="Scrie aici..."
                  data-testid="chef-chat-input"
                  className="flex-1 px-4 py-3 rounded-full border-2 border-brand-line focus:border-brand-orange focus:outline-none text-sm"
                />
                <button
                  onClick={() => send()}
                  disabled={loading || !input.trim()}
                  data-testid="chef-chat-send"
                  className="pill bg-brand-orange text-white px-4 disabled:opacity-50"
                >
                  <Send className="w-4 h-4" strokeWidth={2.6} />
                </button>
              </div>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </>
  );
};
