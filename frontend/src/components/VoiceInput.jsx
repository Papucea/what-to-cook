import { useRef, useState } from "react";
import { Mic, MicOff } from "lucide-react";
import { toast } from "sonner";

export const VoiceInput = ({ onResult }) => {
  const [listening, setListening] = useState(false);
  const recogRef = useRef(null);

  const supported = typeof window !== "undefined" && ("webkitSpeechRecognition" in window || "SpeechRecognition" in window);

  const start = () => {
    if (!supported) {
      toast.error("Browserul tău nu suportă voce");
      return;
    }
    const Recog = window.SpeechRecognition || window.webkitSpeechRecognition;
    const recog = new Recog();
    recog.lang = "ro-RO";
    recog.interimResults = false;
    recog.maxAlternatives = 1;
    recog.continuous = false;
    recog.onresult = (e) => {
      const text = e.results[0]?.[0]?.transcript || "";
      // split by comma / "și" / spaces with food-ish words
      const items = text
        .toLowerCase()
        .split(/[,;]|\bși\b|\bsi\b/)
        .map((s) => s.trim())
        .filter((s) => s.length > 1);
      if (items.length) onResult?.(items);
      else if (text) onResult?.([text.toLowerCase().trim()]);
    };
    recog.onerror = (e) => {
      toast.error("Nu te-am auzit. Mai încearcă.");
      setListening(false);
    };
    recog.onend = () => setListening(false);
    recogRef.current = recog;
    recog.start();
    setListening(true);
  };

  const stop = () => {
    try { recogRef.current?.stop(); } catch (_) {}
    setListening(false);
  };

  if (!supported) return null;

  return (
    <button
      onClick={listening ? stop : start}
      data-testid="voice-input-btn"
      title="Spune ingredientele"
      className={`pill ${
        listening ? "bg-red-500 text-white animate-pulse" : "border-2 border-brand-line hover:border-brand-orange"
      }`}
    >
      {listening ? <MicOff className="w-5 h-5" strokeWidth={2.6} /> : <Mic className="w-5 h-5" strokeWidth={2.6} />}
      {listening ? "Te ascult..." : "Spune"}
    </button>
  );
};
