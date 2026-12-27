import { useCallback, useEffect, useState } from "react";
import { ArrowLeft, MapPin, Search, Star } from "lucide-react";
import { catalogService } from "../services/catalogService";
import { cartService } from "../services/cartService";
import type { DishRead, RestaurantRead } from "../types/api";
import { DishCard } from "./DishCard";

interface ExplorePanelProps {
  token: string | null;
  defaultCity?: string;
  onRequireAuth: () => void;
  onCartUpdated: () => void;
  onNotify: (msg: string, kind: "success" | "error") => void;
}

export function ExplorePanel({
  token,
  defaultCity = "",
  onRequireAuth,
  onCartUpdated,
  onNotify,
}: ExplorePanelProps) {
  const [search, setSearch] = useState("");
  const [city, setCity] = useState(defaultCity);
  const [cuisine, setCuisine] = useState("");
  const [openOnly, setOpenOnly] = useState(true);

  const [restaurants, setRestaurants] = useState<RestaurantRead[]>([]);
  const [loadingRest, setLoadingRest] = useState(false);
  const [restError, setRestError] = useState<string | null>(null);

  const [selectedRestaurant, setSelectedRestaurant] =
    useState<RestaurantRead | null>(null);
  const [menuDishes, setMenuDishes] = useState<DishRead[]>([]);
  const [loadingMenu, setLoadingMenu] = useState(false);
  const [menuError, setMenuError] = useState<string | null>(null);
  const [vegFilter, setVegFilter] = useState<"" | "veg" | "egg" | "nonveg">("");
  const [jainOnly, setJainOnly] = useState(false);
  const [addingDishId, setAddingDishId] = useState<string | null>(null);

  const fetchRestaurants = useCallback(async () => {
    setLoadingRest(true);
    setRestError(null);
    try {
      const res = await catalogService.listRestaurants({
        search: search.trim() || undefined,
        city: city.trim() || undefined,
        cuisine: cuisine.trim() || undefined,
        is_open: openOnly ? true : undefined,
        per_page: 24,
      });
      setRestaurants(res.items);
    } catch (err) {
      setRestError(
        err instanceof Error ? err.message : "Failed to load restaurants."
      );
    } finally {
      setLoadingRest(false);
    }
  }, [search, city, cuisine, openOnly]);

  useEffect(() => {
    fetchRestaurants();
  }, [fetchRestaurants]);

  const fetchMenu = useCallback(
    async (restaurant: RestaurantRead) => {
      setLoadingMenu(true);
      setMenuError(null);
      try {
        const res = await catalogService.getRestaurantMenu(restaurant.id, {
          veg_type: vegFilter || undefined,
          jain_friendly: jainOnly ? true : undefined,
          per_page: 50,
        });
        setMenuDishes(res.items);
      } catch (err) {
        setMenuError(
          err instanceof Error ? err.message : "Failed to load menu."
        );
      } finally {
        setLoadingMenu(false);
      }
    },
    [vegFilter, jainOnly]
  );

  useEffect(() => {
    if (selectedRestaurant) {
      fetchMenu(selectedRestaurant);
    }
  }, [selectedRestaurant, fetchMenu]);

  async function handleAddToCart(dish: DishRead) {
    if (!token) {
      onRequireAuth();
      return;
    }
    setAddingDishId(dish.id);
    try {
      await cartService.addItem(token, dish.id, 1);
      onNotify(`Added ${dish.name} to cart.`, "success");
      onCartUpdated();
    } catch (err) {
      onNotify(
        err instanceof Error ? err.message : "Could not add dish to cart.",
        "error"
      );
    } finally {
      setAddingDishId(null);
    }
  }

  if (selectedRestaurant) {
    return (
      <section className="scroll-pane" aria-label="Restaurant menu">
        <div style={{ display: "flex", alignItems: "center", gap: "0.75rem", flexWrap: "wrap" }}>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => setSelectedRestaurant(null)}
          >
            <ArrowLeft size={16} aria-hidden="true" /> All restaurants
          </button>
          <div>
            <h2 style={{ margin: 0 }}>{selectedRestaurant.name}</h2>
            <div className="muted">
              {selectedRestaurant.cuisine} · {selectedRestaurant.city} ·{" "}
              {selectedRestaurant.open_hours}
            </div>
          </div>
        </div>

        <div className="filter-bar">
          <select
            aria-label="Dietary filter"
            value={vegFilter}
            onChange={(e) =>
              setVegFilter(e.target.value as "" | "veg" | "egg" | "nonveg")
            }
          >
            <option value="">All diets</option>
            <option value="veg">Veg only</option>
            <option value="egg">Eggetarian</option>
            <option value="nonveg">Non-veg</option>
          </select>

          <label style={{ display: "inline-flex", alignItems: "center", gap: "0.4rem", fontSize: "0.9rem" }}>
            <input
              type="checkbox"
              checked={jainOnly}
              onChange={(e) => setJainOnly(e.target.checked)}
            />
            Jain-friendly only
          </label>
        </div>

        {menuError && (
          <div className="banner error" role="alert">
            {menuError}
          </div>
        )}

        {loadingMenu ? (
          <div className="card-grid">
            {[1, 2, 3, 4].map((n) => (
              <div key={n} className="skeleton" />
            ))}
          </div>
        ) : menuDishes.length === 0 ? (
          <div className="card">
            <strong>No dishes match your filters.</strong>
            <span className="muted">Try clearing the diet or Jain filter.</span>
          </div>
        ) : (
          <div className="card-grid">
            {menuDishes.map((dish) => (
              <DishCard
                key={dish.id}
                dish={dish}
                adding={addingDishId === dish.id}
                onAddToCart={handleAddToCart}
              />
            ))}
          </div>
        )}
      </section>
    );
  }

  return (
    <section className="scroll-pane" aria-label="Explore restaurants">
      <search>
        <form
          className="filter-bar"
          onSubmit={(e) => {
            e.preventDefault();
            fetchRestaurants();
          }}
        >
          <input
            type="search"
            aria-label="Search restaurants"
            placeholder="Search restaurant name…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            style={{ flex: "1 1 200px" }}
          />
          <input
            type="text"
            aria-label="City"
            placeholder="City (e.g. Bengaluru)"
            value={city}
            onChange={(e) => setCity(e.target.value)}
          />
          <input
            type="text"
            aria-label="Cuisine"
            placeholder="Cuisine (e.g. Indian)"
            value={cuisine}
            onChange={(e) => setCuisine(e.target.value)}
          />
          <label style={{ display: "inline-flex", alignItems: "center", gap: "0.4rem", fontSize: "0.9rem" }}>
            <input
              type="checkbox"
              checked={openOnly}
              onChange={(e) => setOpenOnly(e.target.checked)}
            />
            Open now
          </label>
          <button type="submit" className="btn btn-primary">
            <Search size={16} aria-hidden="true" /> Search
          </button>
        </form>
      </search>

      {restError && (
        <div className="banner error" role="alert">
          {restError}
        </div>
      )}

      {loadingRest ? (
        <div className="card-grid">
          {[1, 2, 3, 4, 5, 6].map((n) => (
            <div key={n} className="skeleton" />
          ))}
        </div>
      ) : restaurants.length === 0 ? (
        <div className="card">
          <strong>No restaurants found.</strong>
          <span className="muted">
            Adjust your city, cuisine, or open-now filters.
          </span>
        </div>
      ) : (
        <div className="card-grid">
          {restaurants.map((rest) => (
            <article key={rest.id} className="card">
              <div className="card-row">
                <h3>{rest.name}</h3>
                <span className="pill">
                  <Star size={12} aria-hidden="true" /> {rest.rating.toFixed(1)}
                </span>
              </div>
              <div className="muted">
                <MapPin size={13} style={{ verticalAlign: "text-bottom" }} />{" "}
                {rest.city} · {rest.cuisine}
              </div>
              <p className="muted" style={{ margin: 0 }}>
                {rest.description}
              </p>
              <div className="pill-row">
                <span className={`pill ${rest.is_open ? "veg" : "danger"}`}>
                  {rest.is_open ? "Open" : "Closed"}
                </span>
                <span className="pill">{"₹".repeat(rest.price_band)}</span>
                <span className="pill">{rest.open_hours}</span>
              </div>
              <div style={{ marginTop: "auto", paddingTop: "0.35rem" }}>
                <button
                  type="button"
                  className="btn btn-secondary"
                  style={{ width: "100%" }}
                  onClick={() => setSelectedRestaurant(rest)}
                >
                  View Menu
                </button>
              </div>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
