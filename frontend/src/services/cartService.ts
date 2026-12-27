import { apiRequest } from "./apiClient";
import type { CartResponse } from "../types/api";

export const cartService = {
  getCart(token: string): Promise<CartResponse> {
    return apiRequest<CartResponse>("/api/cart", { token });
  },

  addItem(token: string, dish_id: string, quantity = 1): Promise<CartResponse> {
    return apiRequest<CartResponse>("/api/cart/items", {
      method: "POST",
      token,
      body: { dish_id, quantity },
    });
  },

  updateItem(
    token: string,
    itemId: number,
    quantity: number
  ): Promise<CartResponse> {
    return apiRequest<CartResponse>(`/api/cart/items/${itemId}`, {
      method: "PATCH",
      token,
      body: { quantity },
    });
  },

  removeItem(token: string, itemId: number): Promise<CartResponse> {
    return apiRequest<CartResponse>(`/api/cart/items/${itemId}`, {
      method: "DELETE",
      token,
    });
  },

  clearCart(token: string): Promise<CartResponse> {
    return apiRequest<CartResponse>("/api/cart", {
      method: "DELETE",
      token,
    });
  },
};
