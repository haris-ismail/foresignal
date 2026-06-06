import client from "./client";
import type {
  LoginRequest,
  RegisterRequest,
  TokenResponse,
  User,
} from "@/types";

export async function login(data: LoginRequest): Promise<TokenResponse> {
  const response = await client.post<TokenResponse>("/auth/login", data);
  return response.data;
}

export async function register(
  data: RegisterRequest
): Promise<TokenResponse> {
  const response = await client.post<TokenResponse>("/auth/register", data);
  return response.data;
}

export async function refreshToken(
  refresh: string
): Promise<TokenResponse> {
  const response = await client.post<TokenResponse>("/auth/refresh", {
    refresh_token: refresh,
  });
  return response.data;
}

export async function getMe(): Promise<User> {
  const response = await client.get<User>("/auth/me");
  return response.data;
}

export function googleAuthRedirect(): string {
  const baseURL = import.meta.env.VITE_API_BASE_URL || "/api/v1";
  return `${baseURL}/auth/google`;
}

export interface AuthProviders {
  google: boolean;
}

// Public, unauthenticated — safe to call from the login page before any token
// exists. Reports only which SSO providers are configured.
export async function getAuthProviders(): Promise<AuthProviders> {
  const { data } = await client.get<AuthProviders>(
    "/integrations/auth-providers"
  );
  return data;
}
