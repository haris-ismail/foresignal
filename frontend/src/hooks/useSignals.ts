import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { QUERY_KEYS } from "@/lib/constants";
import {
  getSignals,
  getSignal,
  getSignalStats,
  ignoreSignal,
  triggerIngestion,
} from "@/api/signals";
import type { SignalListParams, ManualIngestRequest } from "@/api/signals";

export function useSignals(filters: SignalListParams = {}) {
  return useQuery({
    queryKey: [...QUERY_KEYS.signals, filters],
    queryFn: () => getSignals(filters),
    placeholderData: (prev) => prev,
  });
}

export function useSignal(id: string) {
  return useQuery({
    queryKey: QUERY_KEYS.signal(id),
    queryFn: () => getSignal(id),
    enabled: !!id,
  });
}

export function useSignalStats() {
  return useQuery({
    queryKey: [...QUERY_KEYS.signals, "stats"],
    queryFn: () => getSignalStats(),
  });
}

export function useIgnoreSignal() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: string) => ignoreSignal(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.signals });
      toast.success("Signal ignored");
    },
    onError: () => {
      toast.error("Failed to ignore signal");
    },
  });
}

export function useTriggerIngestion() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: ManualIngestRequest) => triggerIngestion(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.signals });
      toast.success("Ingestion task dispatched. Signals will appear shortly.");
    },
    onError: () => {
      toast.error("Failed to trigger ingestion");
    },
  });
}
