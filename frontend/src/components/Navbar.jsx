import { Link, NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";
import { ChefHat, Heart, History, User, LogOut, Menu, X, Compass } from "lucide-react";
import { useState } from "react";
import { ThemeToggle } from "./ThemeToggle";

const links = [
  { to: "/app", label: "Bucătărie", icon: ChefHat, testid: "nav-kitchen" },
  { to: "/explore", label: "Descoperă", icon: Compass, testid: "nav-explore" },
  { to: "/favorites", label: "Favorite", icon: Heart, testid: "nav-favorites" },
  { to: "/history", label: "Istoric", icon: History, testid: "nav-history" },
  { to: "/profile", label: "Profil", icon: User, testid: "nav-profile" },
];

export const Navbar = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);

  return (
    <header className="sticky top-0 z-40 bg-[var(--brand-card)]/85 backdrop-blur-xl border-b border-brand-line">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 py-4 flex items-center justify-between">
        <Link to={user ? "/app" : "/"} className="flex items-center gap-2 group" data-testid="nav-logo">
          <div className="w-10 h-10 rounded-2xl bg-brand-orange grid place-items-center text-white shadow-pop group-hover:rotate-6 transition-transform">
            <ChefHat strokeWidth={2.6} className="w-5 h-5" />
          </div>
          <span className="font-display font-bold text-xl">Cook It Up</span>
        </Link>

        {user && (
          <nav className="hidden md:flex items-center gap-1">
            {links.map((l) => (
              <NavLink
                key={l.to}
                to={l.to}
                data-testid={l.testid}
                className={({ isActive }) =>
                  `pill ${isActive ? "bg-brand-orange text-white" : "text-brand-ink hover:bg-brand-line/50"}`
                }
              >
                <l.icon className="w-4 h-4" strokeWidth={2.5} />
                {l.label}
              </NavLink>
            ))}
          </nav>
        )}

        <div className="flex items-center gap-2">
          <ThemeToggle />
          {user ? (
            <>
              <span className="hidden lg:inline text-sm text-brand-muted">Salut, <b className="text-brand-ink">{user.name}</b></span>
              <button
                onClick={() => { logout(); navigate("/"); }}
                data-testid="nav-logout-btn"
                className="pill border-2 border-brand-line hover:border-brand-orange hover:text-brand-orange"
              >
                <LogOut className="w-4 h-4" strokeWidth={2.5} />
                <span className="hidden sm:inline">Ieși</span>
              </button>
              <button
                onClick={() => setOpen((o) => !o)}
                className="md:hidden pill border-2 border-brand-line"
                data-testid="nav-mobile-toggle"
              >
                {open ? <X className="w-4 h-4" /> : <Menu className="w-4 h-4" />}
              </button>
            </>
          ) : (
            <>
              <Link to="/explore" className="pill hover:bg-brand-line/50" data-testid="nav-explore-public">Descoperă</Link>
              <Link to="/login" className="pill hover:bg-brand-line/50" data-testid="nav-login-link">Conectează-te</Link>
              <Link
                to="/register"
                className="pill bg-brand-orange text-white hover:bg-brand-orangeDark shadow-pop"
                data-testid="nav-register-link"
              >
                Începe acum
              </Link>
            </>
          )}
        </div>
      </div>
      {user && open && (
        <div className="md:hidden border-t border-brand-line bg-[var(--brand-card)]">
          <div className="px-4 py-3 grid grid-cols-2 gap-2">
            {links.map((l) => (
              <NavLink
                key={l.to}
                to={l.to}
                onClick={() => setOpen(false)}
                data-testid={`${l.testid}-mobile`}
                className={({ isActive }) =>
                  `pill justify-center ${isActive ? "bg-brand-orange text-white" : "border-2 border-brand-line"}`
                }
              >
                <l.icon className="w-4 h-4" strokeWidth={2.5} />
                {l.label}
              </NavLink>
            ))}
          </div>
        </div>
      )}
    </header>
  );
};
