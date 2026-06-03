import { useRef, useState } from "react";
import { Camera, Upload, X, Loader2 } from "lucide-react";
import { toast } from "sonner";
import api from "../lib/api";
import { motion } from "framer-motion";

export const FridgeScan = ({ onIngredientsDetected, onClose }) => {
  const inputRef = useRef(null);
  const cameraRef = useRef(null);
  const [preview, setPreview] = useState(null);
  const [loading, setLoading] = useState(false);

  const handleFile = (file) => {
    if (!file) return;
    if (!/^image\/(jpeg|jpg|png|webp)$/i.test(file.type)) {
      toast.error("Folosește o poză JPG, PNG sau WEBP");
      return;
    }
    if (file.size > 8 * 1024 * 1024) {
      toast.error("Imaginea e prea mare (max 8MB)");
      return;
    }
    const reader = new FileReader();
    reader.onload = async (e) => {
      const dataUrl = e.target.result;
      setPreview(dataUrl);
      await analyze(dataUrl);
    };
    reader.readAsDataURL(file);
  };

  const analyze = async (dataUrl) => {
    setLoading(true);
    try {
      const { data } = await api.post("/ingredients/scan", { image_base64: dataUrl });
      if (data.ingredients?.length) {
        toast.success(`Am găsit ${data.ingredients.length} ingrediente!`);
        onIngredientsDetected?.(data.ingredients);
        onClose?.();
      } else {
        toast.message("Nu am detectat ingrediente clare în poză. Încearcă din nou.");
      }
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Nu am putut analiza poza");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      className="fixed inset-0 bg-brand-ink/70 backdrop-blur-sm z-50 grid place-items-center p-4"
      onClick={onClose}
      data-testid="fridge-scan-modal"
    >
      <motion.div
        initial={{ scale: 0.92, opacity: 0 }}
        animate={{ scale: 1, opacity: 1 }}
        onClick={(e) => e.stopPropagation()}
        className="bg-white rounded-3xl p-6 sm:p-8 max-w-lg w-full"
      >
        <div className="flex items-center justify-between mb-5">
          <h3 className="font-display font-bold text-xl">📸 Scanează frigiderul</h3>
          <button onClick={onClose} data-testid="close-scan-btn" className="text-brand-muted hover:text-brand-ink">
            <X className="w-5 h-5" />
          </button>
        </div>
        <p className="text-brand-muted text-sm mb-5">
          Fă o poză cu ce ai în frigider sau pe masă și AI-ul îți spune ingredientele.
        </p>

        {!preview && !loading && (
          <div className="grid grid-cols-2 gap-3">
            <button
              onClick={() => cameraRef.current?.click()}
              data-testid="scan-camera-btn"
              className="card-soft p-6 flex flex-col items-center gap-2 hover:bg-brand-orange hover:text-white transition-colors"
            >
              <Camera className="w-8 h-8" strokeWidth={2.4} />
              <span className="font-bold">Fă o poză</span>
            </button>
            <button
              onClick={() => inputRef.current?.click()}
              data-testid="scan-upload-btn"
              className="card-soft p-6 flex flex-col items-center gap-2 hover:bg-brand-ink hover:text-white transition-colors"
            >
              <Upload className="w-8 h-8" strokeWidth={2.4} />
              <span className="font-bold">Încarcă</span>
            </button>
          </div>
        )}

        {preview && (
          <div className="relative">
            <img src={preview} alt="preview" className="w-full rounded-2xl mb-3" />
            {loading && (
              <div className="absolute inset-0 bg-brand-ink/50 rounded-2xl grid place-items-center text-white">
                <div className="flex flex-col items-center gap-2">
                  <Loader2 className="w-10 h-10 animate-spin" />
                  <span className="font-bold">AI analizează poza...</span>
                </div>
              </div>
            )}
          </div>
        )}

        <input
          ref={cameraRef}
          type="file"
          accept="image/*"
          capture="environment"
          className="hidden"
          onChange={(e) => handleFile(e.target.files?.[0])}
          data-testid="scan-camera-input"
        />
        <input
          ref={inputRef}
          type="file"
          accept="image/jpeg,image/png,image/webp"
          className="hidden"
          onChange={(e) => handleFile(e.target.files?.[0])}
          data-testid="scan-upload-input"
        />
      </motion.div>
    </div>
  );
};
