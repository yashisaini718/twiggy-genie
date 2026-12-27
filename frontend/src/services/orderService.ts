import { apiRequest } from "./apiClient";
import type {
  OrderCancellationResponse,
  OrderPreviewResponse,
  OrderStatusUpdateResponse,
  OrderTrackingResponse,
  PlaceOrderResponse,
} from "../types/api";

export const orderService = {
  previewOrder(token: string): Promise<OrderPreviewResponse> {
    return apiRequest<OrderPreviewResponse>("/api/orders/preview", {
      method: "POST",
      token,
    });
  },

  placeOrder(
    token: string,
    confirmation_id: string,
    approved = true
  ): Promise<PlaceOrderResponse> {
    return apiRequest<PlaceOrderResponse>("/api/orders/place", {
      method: "POST",
      token,
      body: { confirmation_id, approved },
    });
  },

  trackOrder(token: string, orderId: number): Promise<OrderTrackingResponse> {
    return apiRequest<OrderTrackingResponse>(`/api/orders/${orderId}`, {
      token,
    });
  },

  cancelOrder(
    token: string,
    orderId: number
  ): Promise<OrderCancellationResponse> {
    return apiRequest<OrderCancellationResponse>(
      `/api/orders/${orderId}/cancel`,
      { method: "POST", token }
    );
  },

  simulateNextStatus(
    token: string,
    orderId: number
  ): Promise<OrderStatusUpdateResponse> {
    return apiRequest<OrderStatusUpdateResponse>(
      `/api/orders/${orderId}/simulate-next`,
      { method: "POST", token }
    );
  },
};
