import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AxiosError } from "axios";
import { toast } from "sonner";
import { QUERY_KEYS } from "@/lib/constants";
import {
  getCRMStatus,
  connectSalesforce,
  connectHubSpot,
  disconnectSalesforce,
  disconnectHubSpot,
  triggerCRMSync,
} from "@/api/crm";
import type {
  SalesforceConnectRequest,
  HubSpotConnectRequest,
  CRMSyncRequest,
} from "@/api/crm";

function getMutationErrorMessage(error: unknown, fallback: string): string {
  if (error instanceof AxiosError) {
    const detail = error.response?.data?.detail;
    if (typeof detail === "string") {
      return detail;
    }
  }
  if (error instanceof Error) {
    return error.message;
  }
  return fallback;
}

export function useCRMStatus() {
  return useQuery({
    queryKey: QUERY_KEYS.integrations,
    queryFn: getCRMStatus,
    refetchInterval: 60_000,
  });
}

export function useConnectSalesforce() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: SalesforceConnectRequest) => connectSalesforce(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.integrations });
      toast.success("Salesforce connected successfully");
    },
    onError: (error) => {
      toast.error(getMutationErrorMessage(error, "Failed to connect Salesforce"));
    },
  });
}

export function useConnectHubSpot() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: HubSpotConnectRequest) => connectHubSpot(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.integrations });
      toast.success("HubSpot connected successfully");
    },
    onError: (error) => {
      toast.error(getMutationErrorMessage(error, "Failed to connect HubSpot"));
    },
  });
}

export function useDisconnectSalesforce() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: () => disconnectSalesforce(),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.integrations });
      toast.success("Salesforce disconnected");
    },
    onError: (error) => {
      toast.error(
        getMutationErrorMessage(error, "Failed to disconnect Salesforce")
      );
    },
  });
}

export function useDisconnectHubSpot() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: () => disconnectHubSpot(),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.integrations });
      toast.success("HubSpot disconnected");
    },
    onError: (error) => {
      toast.error(getMutationErrorMessage(error, "Failed to disconnect HubSpot"));
    },
  });
}

export function useCRMSync() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data?: CRMSyncRequest) => triggerCRMSync(data),
    onSuccess: (response) => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.integrations });
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.analytics });
      if (response.success) {
        toast.success("CRM sync completed");
      } else {
        toast.warning("CRM sync completed with some errors");
      }
    },
    onError: (error) => {
      toast.error(getMutationErrorMessage(error, "Failed to sync with CRM"));
    },
  });
}
