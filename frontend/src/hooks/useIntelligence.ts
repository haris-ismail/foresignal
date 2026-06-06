import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  createPlaybook,
  createProspectMemory,
  deletePlaybook,
  getIntegrationStatuses,
  getIntelligenceHeatmap,
  getIntelligenceOverview,
  getNetworkOverview,
  getPlaybookRuns,
  getPlaybooks,
  getProspectMemory,
  getSignalReceipts,
  simulatePlaybook,
  updatePlaybook,
  type PlaybookCreatePayload,
  type PlaybookUpdatePayload,
  type ProspectMemoryCreatePayload,
} from "@/api/intelligence";

export function useIntelligenceOverview() {
  return useQuery({
    queryKey: ["intelligence", "overview"],
    queryFn: getIntelligenceOverview,
  });
}

export function useSignalReceipts(limit: number = 20) {
  return useQuery({
    queryKey: ["intelligence", "receipts", limit],
    queryFn: () => getSignalReceipts(limit),
  });
}

export function useIntelligenceHeatmap() {
  return useQuery({
    queryKey: ["intelligence", "heatmap"],
    queryFn: getIntelligenceHeatmap,
  });
}

export function useIntegrationStatuses() {
  return useQuery({
    queryKey: ["integrations", "status"],
    queryFn: getIntegrationStatuses,
  });
}

export function usePlaybooks() {
  return useQuery({
    queryKey: ["playbooks"],
    queryFn: getPlaybooks,
  });
}

export function usePlaybookRuns(limit: number = 25) {
  return useQuery({
    queryKey: ["playbooks", "runs", limit],
    queryFn: () => getPlaybookRuns(limit),
  });
}

export function useSimulatePlaybook() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: simulatePlaybook,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["playbooks"] });
      queryClient.invalidateQueries({ queryKey: ["playbooks", "runs"] });
    },
  });
}

export function useCreatePlaybook() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: PlaybookCreatePayload) => createPlaybook(payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["playbooks"] });
    },
  });
}

export function useUpdatePlaybook() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: PlaybookUpdatePayload }) =>
      updatePlaybook(id, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["playbooks"] });
    },
  });
}

export function useDeletePlaybook() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => deletePlaybook(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["playbooks"] });
    },
  });
}

export function useNetworkOverview() {
  return useQuery({
    queryKey: ["network", "overview"],
    queryFn: getNetworkOverview,
  });
}

export function useProspectMemory(prospectId: string | null, query?: string) {
  return useQuery({
    queryKey: ["network", "memory", prospectId, query ?? ""],
    queryFn: () => {
      if (!prospectId) throw new Error("prospectId required");
      return getProspectMemory(prospectId, query);
    },
    enabled: Boolean(prospectId),
  });
}

export function useCreateProspectMemory() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      prospectId,
      payload,
    }: {
      prospectId: string;
      payload: ProspectMemoryCreatePayload;
    }) => createProspectMemory(prospectId, payload),
    onSuccess: (_data, variables) => {
      queryClient.invalidateQueries({
        queryKey: ["network", "memory", variables.prospectId],
      });
    },
  });
}
