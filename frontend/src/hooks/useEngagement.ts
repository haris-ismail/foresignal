import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { QUERY_KEYS } from "@/lib/constants";
import {
  getEngagementQueue,
  getEngagements,
  createEngagement,
  approveEngagement,
  rejectEngagement,
  sendEngagement,
  recordReply,
  getEngagementStats,
} from "@/api/engagement";
import type { EngagementListParams } from "@/api/engagement";

export function useEngagementQueue(page: number = 1, pageSize: number = 20) {
  return useQuery({
    queryKey: [...QUERY_KEYS.engagements, "queue", page, pageSize],
    queryFn: () => getEngagementQueue(page, pageSize),
    placeholderData: (prev) => prev,
  });
}

export function useEngagements(filters: EngagementListParams = {}) {
  return useQuery({
    queryKey: [...QUERY_KEYS.engagements, "list", filters],
    queryFn: () => getEngagements(filters),
    placeholderData: (prev) => prev,
  });
}

export function useEngagementStats() {
  return useQuery({
    queryKey: [...QUERY_KEYS.engagements, "stats"],
    queryFn: () => getEngagementStats(),
  });
}

export function useCreateEngagement() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (signalId: string) => createEngagement(signalId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.engagements });
      toast.success("Engagement created and queued for approval");
    },
    onError: () => {
      toast.error("Failed to create engagement");
    },
  });
}

export function useApproveEngagement() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({
      id,
      contentFinal,
    }: {
      id: string;
      contentFinal?: string;
    }) => approveEngagement(id, contentFinal),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.engagements });
      toast.success("Engagement approved");
    },
    onError: () => {
      toast.error("Failed to approve engagement");
    },
  });
}

export function useRejectEngagement() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ id, reason }: { id: string; reason?: string }) =>
      rejectEngagement(id, reason),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.engagements });
      toast.success("Engagement rejected");
    },
    onError: () => {
      toast.error("Failed to reject engagement");
    },
  });
}

export function useSendEngagement() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: string) => sendEngagement(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.engagements });
      toast.success("Engagement sent successfully");
    },
    onError: () => {
      toast.error("Failed to send engagement");
    },
  });
}

export function useRecordReply() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: string) => recordReply(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.engagements });
      toast.success("Reply recorded");
    },
    onError: () => {
      toast.error("Failed to record reply");
    },
  });
}
