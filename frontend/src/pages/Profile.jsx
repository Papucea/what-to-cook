import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Navbar } from "../components/Navbar";
import { useAuth } from "../contexts/AuthContext";
import { User, Save, ChefHat, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { motion } from "framer-motion";

const GENDERS = [
  { id: "masculin", label: "Masculin" },
  { id: "feminin", label: "Feminin" },
  { id: "altul", label: "Altul" },
];

const DIETS = [
  { id: "normal", label: "Normală" },
  { id: "vegetarian", label: "Vegetariană" },
  { id: "vegan", label: "Vegană" },
  { id: "fara_gluten", label: "Fără gluten" },
  { id: "fara_lactoza", label: "Fără lactoză" },
];

const GOALS = [
  { id: "echilibrat", label: "Echilibrat" },
  { id: "slabire", label: "Slăbire" },
  { id: "masa_musculara", label: "Masă musculară" },
  { id: "energie", label: "Mai multă energie" },
];

export default function Profile({ onboarding = false }) {
  const { user, updateProfile } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({
    age: user?.profile?.age || "",
    gender: user?.profile?.gender || "",
    weight_kg: user?.profile?.weight_kg || "",
    height_cm: user?.profile?.height_cm || "",
    diet: user?.profile?.diet || "normal",
    goal: user?.profile?.goal || "echilibrat",
  });
  const [saving, setSaving] = useState(false);

  const isComplete = () =>
    form.age && form.gender && form.weight_kg && form.height_cm && form.diet && form.goal;

  const save = async () => {
    if (onboarding && !isComplete()) {
      toast.error("Te rog completează toate câmpurile pentru a continua");
      return;
    }
    setSaving(true);
    try {
      const payload = {
        ...form,
        age: form.age ? parseInt(form.age) : null,
        weight_kg: form.weight_kg ? parseFloat(form.weight_kg) : null,
        height_cm: form.height_cm ? parseFloat(form.height_cm) : null,
        gender: form.gender || null,
      };
      const updated = await updateProfile(payload);
      toast.success(onboarding ? "Profil complet! Hai să gătim!" : "Profilul a fost salvat!");
      if (onboarding && updated.onboarded) {
        setTimeout(() => navigate("/app"), 300);
      }
    } catch (e) {
      toast.error(e?.response?.data?.detail || "Nu am putut salva profilul");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="min-h-screen bg-brand-bg" data-testid="profile-page">
      {!onboarding && <Navbar />}

      {onboarding && (
        <header className="bg-white border-b border-brand-line">
          <div className="max-w-3xl mx-auto px-4 sm:px-6 py-4 flex items-center gap-2">
            <div className="w-9 h-9 rounded-2xl bg-brand-orange grid place-items-center text-white shadow-pop">
              <ChefHat strokeWidth={2.6} className="w-4 h-4" />
            </div>
            <span className="font-display font-bold text-lg">Cook It Up</span>
            <span className="ml-auto text-xs uppercase tracking-widest text-brand-muted">Pasul 1 din 1 · Profil</span>
          </div>
        </header>
      )}

      <main className="max-w-3xl mx-auto px-4 sm:px-6 py-8 sm:py-12">
        <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}>
          <div className="flex items-center gap-3 mb-8">
            <div className="w-12 h-12 rounded-2xl bg-brand-pink grid place-items-center text-white shadow-pop">
              {onboarding ? <Sparkles className="w-6 h-6" strokeWidth={2.6} /> : <User className="w-6 h-6" strokeWidth={2.6} />}
            </div>
            <div>
              <h1 className="text-3xl sm:text-4xl font-display font-bold">
                {onboarding ? `Bun venit, ${user?.name?.split(" ")[0] || "chef"}!` : "Profilul tău"}
              </h1>
              <p className="text-brand-muted">
                {onboarding
                  ? "Spune-ne câteva detalii ca să-ți recomandăm rețete pe placul tău."
                  : "Ajută-ne să-ți recomandăm rețete mai potrivite."}
              </p>
            </div>
          </div>

          <div className="card-soft p-6 sm:p-8 space-y-8">
            <div>
              <label className="block text-sm uppercase tracking-widest text-brand-muted font-bold mb-3">
                Gen {onboarding && <span className="text-brand-orange">*</span>}
              </label>
              <div className="flex flex-wrap gap-2">
                {GENDERS.map((g) => (
                  <button
                    key={g.id}
                    onClick={() => setForm({ ...form, gender: g.id })}
                    data-testid={`gender-${g.id}`}
                    className={`pill border-2 ${
                      form.gender === g.id ? "bg-brand-orange text-white border-brand-orange" : "border-brand-line"
                    }`}
                  >
                    {g.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="grid sm:grid-cols-3 gap-4">
              {[
                { key: "age", label: "Vârstă (ani)", placeholder: "ex: 18" },
                { key: "weight_kg", label: "Greutate (kg)", placeholder: "ex: 65" },
                { key: "height_cm", label: "Înălțime (cm)", placeholder: "ex: 175" },
              ].map((f) => (
                <div key={f.key}>
                  <label className="block text-sm uppercase tracking-widest text-brand-muted font-bold mb-2">
                    {f.label} {onboarding && <span className="text-brand-orange">*</span>}
                  </label>
                  <input
                    type="number"
                    data-testid={`profile-${f.key}`}
                    value={form[f.key]}
                    onChange={(e) => setForm({ ...form, [f.key]: e.target.value })}
                    placeholder={f.placeholder}
                    className="w-full px-5 py-3 rounded-full border-2 border-brand-line focus:border-brand-orange focus:outline-none"
                  />
                </div>
              ))}
            </div>

            <div>
              <label className="block text-sm uppercase tracking-widest text-brand-muted font-bold mb-3">Dietă</label>
              <div className="flex flex-wrap gap-2">
                {DIETS.map((d) => (
                  <button
                    key={d.id}
                    onClick={() => setForm({ ...form, diet: d.id })}
                    data-testid={`diet-${d.id}`}
                    className={`pill border-2 ${
                      form.diet === d.id ? "bg-brand-green text-white border-brand-green" : "border-brand-line"
                    }`}
                  >
                    {d.label}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <label className="block text-sm uppercase tracking-widest text-brand-muted font-bold mb-3">Obiectiv</label>
              <div className="flex flex-wrap gap-2">
                {GOALS.map((g) => (
                  <button
                    key={g.id}
                    onClick={() => setForm({ ...form, goal: g.id })}
                    data-testid={`goal-${g.id}`}
                    className={`pill border-2 ${
                      form.goal === g.id ? "bg-brand-ink text-white border-brand-ink" : "border-brand-line"
                    }`}
                  >
                    {g.label}
                  </button>
                ))}
              </div>
            </div>

            <button
              onClick={save}
              disabled={saving || (onboarding && !isComplete())}
              data-testid="save-profile-btn"
              className="pill bg-brand-orange text-white px-8 py-4 hover:bg-brand-orangeDark shadow-pop disabled:opacity-50"
            >
              <Save className="w-5 h-5" strokeWidth={2.6} />
              {saving ? "Se salvează..." : onboarding ? "Continuă spre bucătărie" : "Salvează profilul"}
            </button>
          </div>
        </motion.div>
      </main>
    </div>
  );
}
