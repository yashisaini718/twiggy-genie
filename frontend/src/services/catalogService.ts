import { apiRequest } from "./apiClient";
import type {
  DishRead,
  PaginatedResponse,
  RestaurantRead,
} from "../types/api";

function toQuery(params: Record<string, string | number | boolean | undefined | null>): string {
  const qs = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== "") {
      qs.set(k, String(v));
    }
  }
  const str = qs.toString();
  return str ? `?${str}` : "";
}

export const catalogService = {
  listRestaurants(params: {
    page?: number;
    per_page?: number;
    city?: string;
    cuisine?: string;
    is_open?: boolean;
    min_rating?: number;
    max_price_band?: number;
    search?: string;
  } = {}): Promise<PaginatedResponse<RestaurantRead>> {
    return apiRequest<PaginatedResponse<RestaurantRead>>(
      `/api/restaurants${toQuery(params)}`
    );
  },

  getRestaurant(restaurantId: string): Promise<RestaurantRead> {
    return apiRequest<RestaurantRead>(
      `/api/restaurants/${encodeURIComponent(restaurantId)}`
    );
  },

  getRestaurantMenu(
    restaurantId: string,
    params: {
      page?: number;
      per_page?: number;
      veg_type?: "veg" | "egg" | "nonveg";
      jain_friendly?: boolean;
    } = {}
  ): Promise<PaginatedResponse<DishRead>> {
    return apiRequest<PaginatedResponse<DishRead>>(
      `/api/restaurants/${encodeURIComponent(restaurantId)}/menu${toQuery(params)}`
    );
  },

  listDishes(params: {
    page?: number;
    per_page?: number;
    search?: string;
    restaurant_id?: string;
    veg_type?: "veg" | "egg" | "nonveg";
    jain_friendly?: boolean;
    max_price?: number;
  } = {}): Promise<PaginatedResponse<DishRead>> {
    return apiRequest<PaginatedResponse<DishRead>>(
      `/api/dishes${toQuery(params)}`
    );
  },
};
