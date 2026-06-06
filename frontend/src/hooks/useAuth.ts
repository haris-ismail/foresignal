import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { login, register, getMe } from "@/api/auth";
import { useAuthStore } from "@/stores/authStore";
import { ROUTES, QUERY_KEYS } from "@/lib/constants";
import type { LoginRequest, RegisterRequest } from "@/types";
import { AxiosError } from "axios";

function getErrorMessage(error: unknown): string {
  if (error instanceof AxiosError) {
    const detail = error.response?.data?.detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail) && detail.length > 0) {
      return detail[0]?.msg || "An error occurred";
    }
  }
  if (error instanceof Error) return error.message;
  return "An unexpected error occurred";
}

export function useAuth() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { setAuth, clearAuth, user, isAuthenticated } = useAuthStore();

  const loginMutation = useMutation({
    mutationFn: (data: LoginRequest) => login(data),
    onSuccess: async (response) => {
      // Store tokens first
      setAuth(
        {
          access_token: response.access_token,
          refresh_token: response.refresh_token,
        },
        response.user
      );

      // If backend didn't include user, fetch separately
      if (!response.user) {
        try {
          const userData = await getMe();
          useAuthStore.getState().setUser(userData);
        } catch {
          // User will be fetched on next page load
        }
      }

      toast.success("Welcome back!");
      navigate(ROUTES.dashboard);
    },
    onError: (error) => {
      toast.error(getErrorMessage(error));
    },
  });

  const registerMutation = useMutation({
    mutationFn: (data: RegisterRequest) => register(data),
    onSuccess: async (response) => {
      setAuth(
        {
          access_token: response.access_token,
          refresh_token: response.refresh_token,
        },
        response.user
      );

      if (!response.user) {
        try {
          const userData = await getMe();
          useAuthStore.getState().setUser(userData);
        } catch {
          // User will be fetched on next page load
        }
      }

      toast.success("Account created successfully!");
      navigate(ROUTES.dashboard);
    },
    onError: (error) => {
      toast.error(getErrorMessage(error));
    },
  });

  const fetchUser = async () => {
    try {
      const userData = await getMe();
      useAuthStore.getState().setUser(userData);
      return userData;
    } catch {
      clearAuth();
      return null;
    }
  };

  const logout = () => {
    clearAuth();
    queryClient.clear();
    navigate(ROUTES.login);
    toast.success("Signed out successfully");
  };

  return {
    user,
    isAuthenticated,
    loginMutation,
    registerMutation,
    fetchUser,
    logout,
  };
}
