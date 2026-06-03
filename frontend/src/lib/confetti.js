import confetti from "canvas-confetti";

export const burstConfetti = (variant = "default") => {
  const presets = {
    default: { particleCount: 80, spread: 70, origin: { y: 0.65 } },
    sides: { particleCount: 100, angle: 60, spread: 55, origin: { x: 0, y: 0.6 } },
    big: { particleCount: 200, spread: 100, origin: { y: 0.5 }, startVelocity: 50 },
    fire: {
      particleCount: 120,
      spread: 90,
      origin: { y: 0.7 },
      colors: ["#FF5722", "#FFC107", "#E64A19"],
    },
  };
  confetti(presets[variant] || presets.default);
  if (variant === "sides") {
    setTimeout(() => confetti({ particleCount: 100, angle: 120, spread: 55, origin: { x: 1, y: 0.6 } }), 200);
  }
};
