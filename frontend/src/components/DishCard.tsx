import { Clock, Flame, Plus, Star } from "lucide-react";
import type { DishRead } from "../types/api";

interface DishCardProps {
  dish: DishRead;
  adding?: boolean;
  onAddToCart: (dish: DishRead) => void;
}

export function DishCard({ dish, adding, onAddToCart }: DishCardProps) {
  return (
    <article className="card">
      <div className="card-row">
        <h3>{dish.name}</h3>
        <strong>₹{Number(dish.price).toFixed(2)}</strong>
      </div>

      <div className="pill-row">
        <span className={`pill ${dish.veg_type}`}>
          {dish.veg_type === "veg"
            ? "Veg"
            : dish.veg_type === "egg"
              ? "Egg"
              : "Non-Veg"}
        </span>
        {dish.jain_friendly && <span className="pill veg">Jain</span>}
        <span className="pill">
          <Star size={12} aria-hidden="true" /> {dish.rating.toFixed(1)}
        </span>
        <span className="pill">
          <Clock size={12} aria-hidden="true" /> {dish.prep_minutes}m
        </span>
        <span className="pill">
          <Flame size={12} aria-hidden="true" /> Spice {dish.spice_level}/5
        </span>
      </div>

      {dish.allergens.length > 0 && (
        <div className="pill-row">
          {dish.allergens.map((allergen) => (
            <span key={allergen} className="pill danger">
              Contains {allergen}
            </span>
          ))}
        </div>
      )}

      <div style={{ marginTop: "auto", paddingTop: "0.35rem" }}>
        <button
          type="button"
          className="btn btn-primary"
          style={{ width: "100%" }}
          disabled={adding}
          onClick={() => onAddToCart(dish)}
        >
          <Plus size={16} aria-hidden="true" />
          {adding ? "Adding…" : "Add to cart"}
        </button>
      </div>
    </article>
  );
}
