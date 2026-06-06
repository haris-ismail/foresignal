import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { QUERY_KEYS } from "@/lib/constants";
import {
  getDashboardMetrics,
  getFunnel,
  getModelPerformance,
  getPlatformBreakdown,
  getScoreDistribution,
  getRevenueByType,
  createOutcome,
  getOutcomes,
} from "@/api/analytics";
import type { OutcomeCreateRequest } from "@/types";

export function useDashboardMetrics() {
  return useQuery({
    queryKey: QUERY_KEYS.dashboardMetrics,
    queryFn: getDashboardMetrics,
    refetchInterval: 60_000,
  });
}

export function useFunnel(days?: number) {
  return useQuery({
    queryKey: [...QUERY_KEYS.dashboardFunnel, days],
    queryFn: () => getFunnel(days),
    refetchInterval: 60_000,
  });
}

export function usePlatformBreakdown(days?: number) {
  return useQuery({
    queryKey: [...QUERY_KEYS.dashboardPlatforms, days],
    queryFn: () => getPlatformBreakdown(days),
    refetchInterval: 60_000,
  });
}

export function useScoreDistribution() {
  return useQuery({
    queryKey: [...QUERY_KEYS.analytics, "score-distribution"],
    queryFn: getScoreDistribution,
    refetchInterval: 60_000,
  });
}

export function useRevenueByType(days?: number) {
  return useQuery({
    queryKey: [...QUERY_KEYS.analytics, "revenue-by-type", days],
    queryFn: () => getRevenueByType(days),
    refetchInterval: 60_000,
  });
}

export function useModelPerformance() {
  return useQuery({
    queryKey: [...QUERY_KEYS.analytics, "model-performance"],
    queryFn: getModelPerformance,
    refetchInterval: 60_000,
  });
}

export function useCreateOutcome() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: OutcomeCreateRequest) => createOutcome(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.analytics });
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.dashboardMetrics });
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.dashboardFunnel });
      queryClient.invalidateQueries({
        queryKey: QUERY_KEYS.dashboardPlatforms,
      });
      toast.success("Revenue outcome recorded");
    },
    onError: () => {
      toast.error("Failed to record revenue outcome");
    },
  });
}

export function useOutcomes(page: number = 1, pageSize: number = 20) {
  return useQuery({
    queryKey: [...QUERY_KEYS.analytics, "outcomes", page, pageSize],
    queryFn: () => getOutcomes(page, pageSize),
    refetchInterval: 60_000,
  });
}
