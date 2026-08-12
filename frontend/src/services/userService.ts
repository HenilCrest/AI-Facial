// Auth API service (TASK-5.6), typed against API_SPEC.md §8.0.1-8.0.4.
import { apiClient } from "./apiClient";

export interface CurrentUser {
  id: string;
  email: string;
  created_at: string;
}

export interface SignupRequest {
  email: string;
  password: string;
}

export interface SigninRequest {
  email: string;
  password: string;
}

export const userService = {
  /** `POST /api/v1/auth/signup` (§8.0.1). */
  signup(payload: SignupRequest): Promise<CurrentUser> {
    return apiClient.post<CurrentUser>("/api/v1/auth/signup", payload);
  },

  /** `POST /api/v1/auth/signin` (§8.0.2). */
  signin(payload: SigninRequest): Promise<CurrentUser> {
    return apiClient.post<CurrentUser>("/api/v1/auth/signin", payload);
  },

  /** `POST /api/v1/auth/signout` (§8.0.3). */
  signout(): Promise<null> {
    return apiClient.post<null>("/api/v1/auth/signout");
  },

  /** `GET /api/v1/auth/me` (§8.0.4) — bootstraps signed-in/signed-out nav state. */
  getCurrentUser(options?: { signal?: AbortSignal }): Promise<CurrentUser> {
    return apiClient.get<CurrentUser>("/api/v1/auth/me", options);
  },
};
