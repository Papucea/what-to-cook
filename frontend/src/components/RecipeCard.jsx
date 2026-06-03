import { Link } from "react-router-dom";
import { Clock, Flame, Users, Heart } from "lucide-react";
import { motion } from "framer-motion";
import { resolveImageUrl } from "../lib/api";

export const RecipeCard = ({ recipe, isFavorite, onToggleFavorite, index = 0 }) => {
  return (
    <motion.div
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: index * 0.08, type: "spring", stiffness: 80 }}
      className="card-soft overflow-hidden flex flex-col hover:-translate-y-1 hover:shadow-pop transition-all"
      data-testid={`recipe-card-${recipe.id}`}
    >
      <div className="relative h-48 overflow-hidden bg-brand-line">
        <img
          src={resolveImageUrl(recipe.image_url)}
          alt={recipe.title}
          className="w-full h-full object-cover"
          loading="lazy"
          onError={(e) => {
            const fb = recipe.image_fallback_url;
            if (fb && e.currentTarget.src !== fb) {
              e.currentTarget.src = fb;
            }
          }}
        />
        <div className="absolute top-3 left-3 pill bg-white/90 text-brand-ink text-xs">
          <span className="text-brand-green font-bold">{recipe.match_percentage}%</span>
          potrivit
        </div>
        {onToggleFavorite && (
          <button
            onClick={(e) => {
              e.preventDefault();
              onToggleFavorite(recipe.id);
            }}
            data-testid={`fav-toggle-${recipe.id}`}
            className={`absolute top-3 right-3 w-10 h-10 rounded-full grid place-items-center transition-all ${
              isFavorite ? "bg-brand-orange text-white" : "bg-white/90 text-brand-ink hover:text-brand-orange"
            }`}
          >
            <Heart className="w-5 h-5" strokeWidth={2.5} fill={isFavorite ? "white" : "none"} />
          </button>
        )}
      </div>
      <div className="p-5 flex flex-col flex-1">
        <h3 className="font-display font-bold text-xl mb-1 line-clamp-1">{recipe.title}</h3>
        <p className="text-sm text-brand-muted line-clamp-2 mb-4">{recipe.description}</p>

        <div className="flex flex-wrap gap-2 mb-4">
          {(recipe.tags || []).slice(0, 3).map((t) => (
            <span key={t} className="pill bg-brand-yellow/20 text-brand-ink text-xs">
              #{t}
            </span>
          ))}
        </div>

        <div className="mt-auto flex items-center justify-between text-sm text-brand-muted">
          <div className="flex items-center gap-3">
            <span className="flex items-center gap-1">
              <Clock className="w-4 h-4" strokeWidth={2.5} />
              {recipe.cooking_time_minutes}min
            </span>
            <span className="flex items-center gap-1">
              <Flame className="w-4 h-4" strokeWidth={2.5} />
              {recipe.calories_per_serving}kcal
            </span>
            <span className="flex items-center gap-1">
              <Users className="w-4 h-4" strokeWidth={2.5} />
              {recipe.servings}
            </span>
          </div>
        </div>

        <Link
          to={`/recipe/${recipe.id}`}
          data-testid={`open-recipe-${recipe.id}`}
          className="mt-4 pill justify-center bg-brand-ink text-white hover:bg-brand-orange transition-colors"
        >
          Vezi rețeta
        </Link>
      </div>
    </motion.div>
  );
};
