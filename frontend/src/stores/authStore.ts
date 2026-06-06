import { create } from "zustand";
import type { Organization, User } from "@/types";

interface AuthState {
  user: User | null;
  org: Organization | null;
  accessToken: string | null;
  refreshToken: string | null;
  isAuthenticated: boolean;
  setAuth: (
    tokens: { access_token: string; refresh_token: string },
    user: User
  ) => void;
  clearAuth: () => void;
  setUser: (user: User) => void;
  setOrg: (org: Organization) => void;
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  org: null,
  accessToken: localStorage.getItem("access_token"),
  refreshToken: localStorage.getItem("refresh_token"),
  isAuthenticated: !!localStorage.getItem("access_token"),

  setAuth: (tokens, user) => {
    localStorage.setItem("access_token", tokens.access_token);
    localStorage.setItem("refresh_token", tokens.refresh_token);
    set({
      accessToken: tokens.access_token,
      refreshToken: tokens.refresh_token,
      user,
      isAuthenticated: true,
    });
  },

  clearAuth: () => {
    localStorage.removeItem("access_token");
    localStorage.removeItem("refresh_token");
    set({
      accessToken: null,
      refreshToken: null,
      user: null,
      org: null,
      isAuthenticated: false,
    });
  },

  setUser: (user) => set({ user }),

  setOrg: (org) => set({ org }),
}));
