import { useEffect, useState } from "react";
import { Sun, Moon } from "lucide-react";
import { useTheme } from "../contexts/ThemeContext";

export const ThemeToggle = () => {
  const { theme, toggle } = useTheme();
  return (
    <button
      onClick={toggle}
      data-testid="theme-toggle-btn"
      title={theme === "dark" ? "Mod luminos" : "Mod întunecat"}
      className="pill border-2 border-brand-line hover:border-brand-orange w-10 h-10 p-0 justify-center"
    >
      {theme === "dark" ? <Sun className="w-4 h-4" strokeWidth={2.6} /> : <Moon className="w-4 h-4" strokeWidth={2.6} />}
    </button>
  );
};
