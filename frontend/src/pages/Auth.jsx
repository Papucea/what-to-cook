import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";
import { ChefHat, Mail, Lock, User as UserIcon, ArrowRight } from "lucide-react";
import { toast } from "sonner";
import { motion } from "framer-motion";

export default function Auth({ mode }) {
  const isLogin = mode === "login";
  const { login, register } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ name: "", email: "", password: "" });
  const [loading, setLoading] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      if (isLogin) {
        const u = await login(form.email, form.password);
        toast.success("Bine ai revenit!");
        navigate(u.onboarded ? "/app" : "/onboarding");
      } else {
        await register(form.name, form.email, form.password);
        toast.success("Cont creat! Hai să completăm profilul.");
        navigate("/onboarding");
      }
    } catch (err) {
      const detail = err?.response?.data?.detail || "Ceva nu a mers bine";
      toast.error(detail);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen grid lg:grid-cols-2" data-testid="auth-page">
      <div className="flex items-center justify-center p-6 sm:p-12 bg-brand-bg">
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          className="w-full max-w-md"
        >
          <Link to="/" className="flex items-center gap-2 mb-10" data-testid="auth-logo-link">
            <div className="w-10 h-10 rounded-2xl bg-brand-orange grid place-items-center text-white shadow-pop">
              <ChefHat strokeWidth={2.6} className="w-5 h-5" />
            </div>
            <span className="font-display font-bold text-xl">Cook It Up</span>
          </Link>

          <h1 className="text-3xl sm:text-4xl font-display font-bold mb-2">
            {isLogin ? "Bine ai revenit!" : "Hai să gătim ceva bun!"}
          </h1>
          <p className="text-brand-muted mb-8">
            {isLogin ? "Conectează-te ca să continui." : "Creează un cont gratuit în 30 de secunde."}
          </p>

          <form onSubmit={submit} className="space-y-4" data-testid="auth-form">
            {!isLogin && (
              <div className="relative">
                <UserIcon className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-brand-muted" strokeWidth={2.4} />
                <input
                  data-testid="auth-name-input"
                  type="text"
                  required
                  placeholder="Cum te numești?"
                  value={form.name}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                  className="w-full pl-12 pr-4 py-4 rounded-full border-2 border-brand-line bg-white focus:border-brand-orange focus:outline-none text-base"
                />
              </div>
            )}
            <div className="relative">
              <Mail className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-brand-muted" strokeWidth={2.4} />
              <input
                data-testid="auth-email-input"
                type="email"
                required
                placeholder="email@exemplu.com"
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                className="w-full pl-12 pr-4 py-4 rounded-full border-2 border-brand-line bg-white focus:border-brand-orange focus:outline-none text-base"
              />
            </div>
            <div className="relative">
              <Lock className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-brand-muted" strokeWidth={2.4} />
              <input
                data-testid="auth-password-input"
                type="password"
                required
                minLength={6}
                placeholder="Parolă (min. 6 caractere)"
                value={form.password}
                onChange={(e) => setForm({ ...form, password: e.target.value })}
                className="w-full pl-12 pr-4 py-4 rounded-full border-2 border-brand-line bg-white focus:border-brand-orange focus:outline-none text-base"
              />
            </div>

            <button
              type="submit"
              disabled={loading}
              data-testid="auth-submit-btn"
              className="w-full pill justify-center bg-brand-orange text-white py-4 text-base hover:bg-brand-orangeDark shadow-pop disabled:opacity-60"
            >
              {loading ? "Se procesează..." : isLogin ? "Conectează-te" : "Creează cont"}
              {!loading && <ArrowRight className="w-5 h-5" strokeWidth={2.6} />}
            </button>
          </form>

          <p className="mt-6 text-sm text-brand-muted text-center">
            {isLogin ? "Nu ai cont încă?" : "Ai deja cont?"}{" "}
            <Link
              to={isLogin ? "/register" : "/login"}
              className="text-brand-orange font-bold hover:underline"
              data-testid="auth-switch-link"
            >
              {isLogin ? "Înregistrează-te" : "Conectează-te"}
            </Link>
          </p>
        </motion.div>
      </div>

      <div className="hidden lg:block relative overflow-hidden">
        <img
          src="https://images.unsplash.com/photo-1556910103-1c02745aae4d?w=1200&q=80"
          alt="cooking"
          className="absolute inset-0 w-full h-full object-cover"
        />
        <div className="absolute inset-0 bg-brand-ink/40" />
        <div className="absolute inset-0 flex flex-col items-center justify-center p-12 text-white text-center">
          <div className="max-w-md">
            <h2 className="text-4xl font-display font-bold mb-4 leading-tight">
              Transformă "nimic în frigider" într-o cină de chef.
            </h2>
            <p className="text-white/80">
              Sute de rețete personalizate doar pe baza a ce ai deja acasă.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
