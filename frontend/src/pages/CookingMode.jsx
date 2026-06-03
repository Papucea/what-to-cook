import { useEffect, useRef, useState } from "react";
import { useParams, useNavigate, Link } from "react-router-dom";
import { ArrowLeft, Check, X, Play, Pause, RotateCcw, ChevronLeft, ChevronRight, Trophy } from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import api, { resolveImageUrl } from "../lib/api";
import { burstConfetti } from "../lib/confetti";

const detectMinutes = (text) => {
  const m = text.match(/(\d{1,3})\s*(min(?:ute)?|min)/i);
  if (m) return parseInt(m[1]);
  return null;
};

export default function CookingMode() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [recipe, setRecipe] = useState(null);
  const [idx, setIdx] = useState(0);
  const [done, setDone] = useState(new Set());
  const [timer, setTimer] = useState(null); // seconds remaining
  const [running, setRunning] = useState(false);
  const intervalRef = useRef(null);
  const wakeLockRef = useRef(null);

  useEffect(() => {
    (async () => {
      try {
        const { data } = await api.get(`/recipes/${id}`);
        setRecipe(data);
      } catch {
        navigate("/app");
      }
    })();
  }, [id, navigate]);

  // Wake lock to keep screen on
  useEffect(() => {
    const lock = async () => {
      try {
        if ("wakeLock" in navigator) {
          wakeLockRef.current = await navigator.wakeLock.request("screen");
        }
      } catch (_) {}
    };
    lock();
    return () => {
      try {
        wakeLockRef.current?.release?.();
      } catch (_) {}
    };
  }, []);

  // Timer tick
  useEffect(() => {
    if (!running) return;
    intervalRef.current = setInterval(() => {
      setTimer((t) => {
        if (t === null) return null;
        if (t <= 1) {
          setRunning(false);
          clearInterval(intervalRef.current);
          burstConfetti("default");
          try {
            // beep
            const ctx = new (window.AudioContext || window.webkitAudioContext)();
            const o = ctx.createOscillator();
            const g = ctx.createGain();
            o.connect(g);
            g.connect(ctx.destination);
            o.frequency.value = 880;
            g.gain.value = 0.3;
            o.start();
            setTimeout(() => { o.stop(); ctx.close(); }, 500);
          } catch (_) {}
          return 0;
        }
        return t - 1;
      });
    }, 1000);
    return () => clearInterval(intervalRef.current);
  }, [running]);

  if (!recipe) {
    return <div className="min-h-screen grid place-items-center text-brand-muted">Se încarcă...</div>;
  }

  const steps = recipe.steps || [];
  const total = steps.length;
  const currentStep = steps[idx] || "";
  const minutesInStep = detectMinutes(currentStep);

  const startTimer = () => {
    if (minutesInStep) {
      setTimer(minutesInStep * 60);
      setRunning(true);
    }
  };
  const stopTimer = () => setRunning(false);
  const resetTimer = () => {
    setRunning(false);
    setTimer(null);
  };
  const fmt = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;

  const next = () => {
    setDone((prev) => {
      const n = new Set(prev);
      n.add(idx);
      return n;
    });
    resetTimer();
    if (idx + 1 < total) setIdx(idx + 1);
    else {
      burstConfetti("big");
      setTimeout(() => burstConfetti("fire"), 400);
    }
  };

  const prev = () => {
    resetTimer();
    if (idx > 0) setIdx(idx - 1);
  };

  const completed = done.size === total;
  const progress = Math.round((done.size / Math.max(total, 1)) * 100);

  return (
    <div className="min-h-screen bg-brand-ink text-white relative overflow-hidden" data-testid="cooking-mode">
      {/* image backdrop */}
      <div className="absolute inset-0 opacity-20">
        <img
          src={resolveImageUrl(recipe.image_url)}
          alt=""
          className="w-full h-full object-cover blur-2xl scale-110"
          onError={(e) => { if (recipe.image_fallback_url) e.currentTarget.src = recipe.image_fallback_url; }}
        />
      </div>
      <div className="relative z-10 max-w-3xl mx-auto px-4 sm:px-6 py-6 min-h-screen flex flex-col">
        {/* Header */}
        <div className="flex items-center justify-between mb-6">
          <button onClick={() => navigate(`/recipe/${id}`)} data-testid="exit-cook-mode" className="pill border-2 border-white/30 hover:border-white">
            <ArrowLeft className="w-4 h-4" strokeWidth={2.6} />
            Ieși
          </button>
          <div className="text-sm text-white/70">Mod gătit · {recipe.title}</div>
        </div>

        {/* Progress */}
        <div className="mb-6">
          <div className="flex items-center justify-between mb-2 text-sm">
            <span className="text-white/70">Pasul {idx + 1} din {total}</span>
            <span className="text-white/70">{progress}% terminat</span>
          </div>
          <div className="h-2 rounded-full bg-white/15 overflow-hidden">
            <motion.div
              className="h-full bg-brand-orange"
              animate={{ width: `${progress}%` }}
              transition={{ duration: 0.4 }}
            />
          </div>
        </div>

        {/* Main step card */}
        {!completed ? (
          <AnimatePresence mode="wait">
            <motion.div
              key={idx}
              initial={{ opacity: 0, x: 30 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -30 }}
              transition={{ duration: 0.25 }}
              className="flex-1 flex flex-col items-center justify-center text-center"
            >
              <div className="w-20 h-20 rounded-3xl bg-brand-orange grid place-items-center text-4xl font-display font-bold mb-6 shadow-pop">
                {idx + 1}
              </div>
              <p className="text-2xl sm:text-4xl font-display leading-tight max-w-2xl px-4 mb-8" data-testid={`cook-step-text-${idx}`}>
                {currentStep}
              </p>
              {minutesInStep && (
                <div className="card-soft bg-white/10 border-white/20 p-6 mb-6 inline-flex flex-col items-center gap-3 backdrop-blur" data-testid="cook-timer">
                  <div className="text-6xl font-display font-bold tabular-nums">
                    {timer === null ? `${minutesInStep}:00` : fmt(timer)}
                  </div>
                  <div className="flex gap-2">
                    {!running ? (
                      <button onClick={startTimer} data-testid="timer-start" className="pill bg-brand-orange text-white">
                        <Play className="w-4 h-4" strokeWidth={2.6} fill="white" />
                        Pornește timer
                      </button>
                    ) : (
                      <button onClick={stopTimer} data-testid="timer-pause" className="pill bg-brand-yellow text-brand-ink">
                        <Pause className="w-4 h-4" strokeWidth={2.6} fill="currentColor" />
                        Pauză
                      </button>
                    )}
                    <button onClick={resetTimer} data-testid="timer-reset" className="pill border-2 border-white/30 text-white">
                      <RotateCcw className="w-4 h-4" strokeWidth={2.6} />
                    </button>
                  </div>
                </div>
              )}
            </motion.div>
          </AnimatePresence>
        ) : (
          <motion.div
            initial={{ scale: 0.9, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            className="flex-1 flex flex-col items-center justify-center text-center px-4"
          >
            <Trophy className="w-24 h-24 text-brand-yellow mb-4" strokeWidth={2.2} />
            <h2 className="text-4xl sm:text-5xl font-display font-bold mb-3">Felicitări, chef!</h2>
            <p className="text-white/70 mb-8 text-lg">Ai terminat de gătit <b className="text-white">{recipe.title}</b>. Poftă bună!</p>
            <div className="flex flex-wrap gap-3 justify-center">
              <Link to={`/recipe/${id}`} data-testid="back-to-recipe" className="pill bg-white text-brand-ink">
                Vezi rețeta
              </Link>
              <Link to="/app" data-testid="cook-more" className="pill bg-brand-orange text-white shadow-pop">
                Gătește altceva
              </Link>
            </div>
          </motion.div>
        )}

        {/* Footer nav */}
        {!completed && (
          <div className="mt-auto pt-6 flex items-center justify-between gap-3">
            <button
              onClick={prev}
              disabled={idx === 0}
              data-testid="cook-prev"
              className="pill border-2 border-white/30 disabled:opacity-30"
            >
              <ChevronLeft className="w-5 h-5" strokeWidth={2.6} />
              Înapoi
            </button>
            <button
              onClick={next}
              data-testid="cook-next"
              className="pill bg-brand-orange text-white px-6 py-3 shadow-pop"
            >
              <Check className="w-5 h-5" strokeWidth={2.8} />
              {idx + 1 === total ? "Termin" : "Pasul următor"}
              {idx + 1 < total && <ChevronRight className="w-5 h-5" strokeWidth={2.6} />}
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
