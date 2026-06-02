import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import { Sparkles, Salad, ChefHat, Heart, ArrowRight, Carrot, Apple, Egg } from "lucide-react";
import { Navbar } from "../components/Navbar";

const features = [
  {
    icon: Salad,
    color: "bg-brand-green",
    title: "Folosește ce ai în casă",
    text: "Introdu ingredientele din frigider și cămară, iar AI-ul îți creează rețete pe loc.",
  },
  {
    icon: Sparkles,
    color: "bg-brand-orange",
    title: "Personalizat pentru tine",
    text: "Pe baza vârstei, genului și obiectivelor tale, primești sugestii potrivite.",
  },
  {
    icon: Heart,
    color: "bg-brand-pink",
    title: "Salvează preferatele",
    text: "Bifează rețetele care ți-au plăcut și revino la ele oricând.",
  },
];

const ingredients = ["ouă", "roșii", "brânză", "paste", "pui", "ardei", "ceapă", "usturoi", "spanac", "lapte"];

export default function Landing() {
  return (
    <div className="min-h-screen bg-brand-bg" data-testid="landing-page">
      <Navbar />

      {/* HERO */}
      <section className="relative overflow-hidden">
        <div className="absolute inset-0 bg-grid opacity-60 pointer-events-none" />
        <div className="max-w-7xl mx-auto px-4 sm:px-6 pt-12 sm:pt-20 pb-16 grid lg:grid-cols-2 gap-10 items-center">
          <div>
            <motion.div
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              className="pill bg-brand-yellow/30 text-brand-ink font-semibold mb-6"
            >
              <Sparkles className="w-4 h-4 text-brand-orange" strokeWidth={2.6} />
              Proiect de Atestat · Cook It Up
            </motion.div>

            <motion.h1
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.05 }}
              className="text-4xl sm:text-5xl lg:text-6xl font-display font-bold leading-[1.05] tracking-tight"
            >
              Nu mai știi <span className="text-brand-orange">ce să mănânci</span>?
              <br />
              Noi <span className="underline decoration-brand-yellow decoration-4 underline-offset-4">știm</span>.
            </motion.h1>

            <motion.p
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.15 }}
              className="mt-6 text-lg text-brand-muted max-w-xl leading-relaxed"
            >
              Spune-ne ce ai prin frigider — noi îți compunem rețete delicioase, pas cu pas,
              adaptate poftei și profilului tău. Fără bătaie de cap, fără ingrediente pe care nu le ai.
            </motion.p>

            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.25 }}
              className="mt-8 flex flex-wrap gap-3"
            >
              <Link
                to="/register"
                data-testid="landing-cta-register"
                className="pill bg-brand-orange text-white text-base px-6 py-3 hover:bg-brand-orangeDark shadow-pop hover:-translate-y-0.5 transition-all"
              >
                Începe gratuit
                <ArrowRight className="w-5 h-5" strokeWidth={2.6} />
              </Link>
              <Link
                to="/login"
                data-testid="landing-cta-login"
                className="pill border-2 border-brand-ink text-brand-ink text-base px-6 py-3 hover:bg-brand-ink hover:text-white transition-all"
              >
                Am deja cont
              </Link>
            </motion.div>

            <div className="mt-10 flex flex-wrap gap-2">
              <span className="text-xs uppercase tracking-widest text-brand-muted w-full mb-1">Funcționează cu:</span>
              {ingredients.slice(0, 6).map((i, idx) => (
                <motion.span
                  key={i}
                  initial={{ scale: 0, opacity: 0 }}
                  animate={{ scale: 1, opacity: 1 }}
                  transition={{ delay: 0.35 + idx * 0.05, type: "spring" }}
                  className="pill border-2 border-brand-green text-brand-greenDark bg-white"
                >
                  {i}
                </motion.span>
              ))}
            </div>
          </div>

          {/* Hero image card collage */}
          <motion.div
            initial={{ opacity: 0, scale: 0.95 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ delay: 0.2 }}
            className="relative h-[440px] hidden lg:block"
          >
            <div className="absolute top-0 right-0 w-72 h-80 rounded-3xl overflow-hidden shadow-pop rotate-3">
              <img
                src="https://images.unsplash.com/photo-1556910103-1c02745aae4d?w=600&q=80"
                alt="cooking"
                className="w-full h-full object-cover"
              />
            </div>
            <div className="absolute bottom-0 left-0 w-64 h-72 rounded-3xl overflow-hidden shadow-pop -rotate-6 border-4 border-white">
              <img
                src="https://images.pexels.com/photos/5436108/pexels-photo-5436108.jpeg?w=600"
                alt="veggies"
                className="w-full h-full object-cover"
              />
            </div>
            <motion.div
              animate={{ y: [0, -10, 0] }}
              transition={{ duration: 4, repeat: Infinity }}
              className="absolute top-32 left-8 card-soft p-4 flex items-center gap-3 z-10"
            >
              <div className="w-10 h-10 rounded-xl bg-brand-orange grid place-items-center text-white">
                <ChefHat className="w-5 h-5" strokeWidth={2.6} />
              </div>
              <div>
                <div className="font-display font-bold text-sm">Paste cu roșii</div>
                <div className="text-xs text-brand-muted">15 min · 92% potrivit</div>
              </div>
            </motion.div>
            <motion.div
              animate={{ rotate: [0, 8, 0] }}
              transition={{ duration: 3, repeat: Infinity }}
              className="absolute top-4 left-4 w-14 h-14 rounded-2xl bg-brand-yellow grid place-items-center shadow-pop"
            >
              <Carrot className="w-7 h-7 text-brand-orangeDark" strokeWidth={2.5} />
            </motion.div>
            <motion.div
              animate={{ rotate: [0, -8, 0] }}
              transition={{ duration: 3.4, repeat: Infinity }}
              className="absolute bottom-32 right-4 w-14 h-14 rounded-2xl bg-brand-green grid place-items-center shadow-pop"
            >
              <Apple className="w-7 h-7 text-white" strokeWidth={2.5} />
            </motion.div>
            <motion.div
              animate={{ rotate: [0, 8, 0] }}
              transition={{ duration: 4, repeat: Infinity }}
              className="absolute bottom-4 left-44 w-14 h-14 rounded-2xl bg-brand-pink grid place-items-center shadow-pop"
            >
              <Egg className="w-7 h-7 text-white" strokeWidth={2.5} />
            </motion.div>
          </motion.div>
        </div>
      </section>

      {/* FEATURES */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 py-16">
        <div className="text-center max-w-2xl mx-auto mb-12">
          <h2 className="text-3xl sm:text-4xl font-display font-bold mb-3">Cum funcționează</h2>
          <p className="text-brand-muted">Trei pași simpli ca să nu mai stai 20 de minute cu ușa frigiderului deschisă.</p>
        </div>
        <div className="grid md:grid-cols-3 gap-6">
          {features.map((f, i) => (
            <motion.div
              key={f.title}
              initial={{ opacity: 0, y: 20 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true }}
              transition={{ delay: i * 0.1 }}
              className="card-soft p-8"
            >
              <div className={`w-14 h-14 rounded-2xl ${f.color} grid place-items-center text-white shadow-pop mb-5`}>
                <f.icon className="w-7 h-7" strokeWidth={2.5} />
              </div>
              <h3 className="font-display font-bold text-xl mb-2">{f.title}</h3>
              <p className="text-brand-muted leading-relaxed">{f.text}</p>
            </motion.div>
          ))}
        </div>
      </section>

      {/* CTA */}
      <section className="max-w-5xl mx-auto px-4 sm:px-6 pb-20">
        <div className="rounded-[36px] bg-brand-ink p-10 sm:p-16 text-center relative overflow-hidden">
          <div className="absolute -top-8 -right-8 w-40 h-40 rounded-full bg-brand-orange opacity-30 blur-2xl" />
          <div className="absolute -bottom-8 -left-8 w-40 h-40 rounded-full bg-brand-yellow opacity-30 blur-2xl" />
          <h2 className="text-3xl sm:text-5xl font-display font-bold text-white mb-4 relative">
            Gata cu <span className="text-brand-yellow">"nu știu ce să mănânc"</span>.
          </h2>
          <p className="text-white/70 max-w-xl mx-auto mb-8 relative">
            Creează-ți contul, introdu ingredientele și lasă-ne pe noi să gândim în locul tău.
          </p>
          <Link
            to="/register"
            data-testid="landing-cta-bottom"
            className="pill bg-brand-orange text-white text-base px-8 py-4 hover:bg-brand-orangeDark inline-flex shadow-pop hover:-translate-y-0.5 transition-all relative"
          >
            Vreau să încerc
            <ArrowRight className="w-5 h-5" strokeWidth={2.6} />
          </Link>
        </div>
      </section>

      <footer className="border-t border-brand-line py-8 text-center text-sm text-brand-muted">
        Cook It Up · Proiect de Atestat · 2026
      </footer>
    </div>
  );
}
