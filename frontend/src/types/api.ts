export type DietType = "veg" | "jain" | "eggetarian" | "nonveg";

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  per_page: number;
  total_pages: number;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
}

export interface UserResponse {
  id: number;
  email: string;
}

export interface UserProfileRequest {
  city: string;
  diet: DietType;
  allergens: string[];
  default_budget: number;
  address: string | null;
}

export interface UserProfileResponse extends UserProfileRequest {
  user_id: number;
  latitude: number | null;
  longitude: number | null;
}

export interface RestaurantRead {
  id: string;
  name: string;
  city: string;
  cuisine: string;
  description: string;
  lat: number;
  lng: number;
  rating: number;
  open_hours: string;
  is_open: boolean;
  price_band: number;
}

export interface DishRead {
  id: string;
  restaurant_id: string;
  name: string;
  veg_type: "veg" | "egg" | "nonveg";
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[];
  price: number;
  prep_minutes: number;
  rating: number;
}

export interface CartRestaurantResponse {
  id: string;
  name: string;
}

export interface CartItemResponse {
  id: number;
  dish_id: string;
  name: string;
  veg_type: string;
  quantity: number;
  unit_price: string | number;
  line_total: string | number;
}

export interface CartResponse {
  cart_id: number | null;
  restaurant: CartRestaurantResponse | null;
  items: CartItemResponse[];
  subtotal: string | number;
}

export interface OrderPreviewItem {
  dish_id: string;
  dish_name: string;
  quantity: number;
  unit_price: string | number;
  line_total: string | number;
}

export interface OrderPreviewResponse {
  confirmation_id: string;
  expires_at: string;
  restaurant: CartRestaurantResponse;
  items: OrderPreviewItem[];
  subtotal: string | number;
  delivery_fee: string | number;
  total_amount: string | number;
  distance_km: string | number;
  travel_duration_minutes: number;
  preparation_minutes?: number;
  estimated_delivery_minutes?: number;
}

export interface OrderItemResponse {
  dish_id: string;
  dish_name: string;
  quantity: number;
  unit_price: string | number;
}

export interface PlaceOrderResponse {
  order_id: number;
  status: string;
  restaurant_name: string;
  items: OrderItemResponse[];
  subtotal: string | number;
  delivery_fee: string | number;
  total_amount: string | number;
  delivery_address: string;
  created_at: string;
}

export interface OrderTrackingResponse extends PlaceOrderResponse {
  updated_at: string;
}

export interface OrderCancellationResponse {
  order_id: number;
  status: string;
  message: string;
}

export interface OrderStatusUpdateResponse {
  order_id: number;
  previous_status: string;
  status: string;
  message: string;
}

export interface ChatResponse {
  conversation_id: string;
  reply: string;
  pending_confirmation: OrderPreviewResponse | null;
}
