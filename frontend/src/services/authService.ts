import { apiRequest } from "./apiClient";
import type { TokenResponse, UserResponse } from "../types/api";

export const authService = {
  signup(email: string, password: string): Promise<UserResponse> {
    return apiRequest<UserResponse>("/api/auth/signup", {
      method: "POST",
      body: { email, password },
    });
  },

  login(email: string, password: string): Promise<TokenResponse> {
    return apiRequest<TokenResponse>("/api/auth/login", {
      method: "POST",
      body: { email, password },
    });
  },
};
