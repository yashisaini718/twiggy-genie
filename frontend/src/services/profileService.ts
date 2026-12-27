import { apiRequest } from "./apiClient";
import type { UserProfileRequest, UserProfileResponse } from "../types/api";

export const profileService = {
  getProfile(token: string): Promise<UserProfileResponse> {
    return apiRequest<UserProfileResponse>("/api/users/me/profile", { token });
  },

  saveProfile(
    token: string,
    payload: UserProfileRequest
  ): Promise<UserProfileResponse> {
    return apiRequest<UserProfileResponse>("/api/users/me/profile", {
      method: "PUT",
      token,
      body: payload,
    });
  },

  deleteProfile(token: string): Promise<{ message: string }> {
    return apiRequest<{ message: string }>("/api/users/me/profile", {
      method: "DELETE",
      token,
    });
  },
};
