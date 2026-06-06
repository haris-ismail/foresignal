import client from "./client";
import {
  connectDemoHubSpot,
  connectDemoSalesforce,
  disconnectDemoCRM,
  getDemoCRMStatus,
  syncDemoCRM,
} from "@/lib/demoData";
import {
  assertCredential,
  simulateLatency,
  withDemoFallback,
} from "@/lib/demoMode";

// ── Types ────────────────────────────────────────────────────

export interface CRMConnectionStatus {
  connected: boolean;
  instance_url?: string | null;
  connected_at?: string | null;
}

export interface CRMStatusResponse {
  salesforce: CRMConnectionStatus;
  hubspot: CRMConnectionStatus;
  last_sync_at: string | null;
}

export interface CRMSyncResponse {
  success: boolean;
  message: string;
  details: Record<string, unknown> | null;
}

export interface SalesforceConnectRequest {
  access_token: string;
  instance_url: string;
}

export interface HubSpotConnectRequest {
  api_key: string;
}

export interface CRMSyncRequest {
  signal_id?: string;
  outcome_id?: string;
  crm_platform?: string;
}

// ── API Functions ────────────────────────────────────────────

export async function getCRMStatus(): Promise<CRMStatusResponse> {
  return withDemoFallback(
    async () => {
      const { data } = await client.get<CRMStatusResponse>("/crm/status");
      return data;
    },
    () => getDemoCRMStatus()
  );
}

export async function connectSalesforce(
  payload: SalesforceConnectRequest
): Promise<CRMSyncResponse> {
  assertCredential(payload.access_token, "Salesforce access token");
  assertCredential(payload.instance_url, "Salesforce instance URL");

  return withDemoFallback(
    async () => {
      const { data } = await client.post<CRMSyncResponse>(
        "/crm/salesforce/connect",
        payload
      );
      return data;
    },
    async () => {
      await simulateLatency();
      return connectDemoSalesforce(payload);
    }
  );
}

export async function connectHubSpot(
  payload: HubSpotConnectRequest
): Promise<CRMSyncResponse> {
  assertCredential(payload.api_key, "HubSpot API key");

  return withDemoFallback(
    async () => {
      const { data } = await client.post<CRMSyncResponse>(
        "/crm/hubspot/connect",
        payload
      );
      return data;
    },
    async () => {
      await simulateLatency();
      return connectDemoHubSpot(payload);
    }
  );
}

export async function disconnectSalesforce(): Promise<CRMSyncResponse> {
  return withDemoFallback(
    async () => {
      const { data } = await client.post<CRMSyncResponse>(
        "/crm/salesforce/disconnect"
      );
      return data;
    },
    async () => {
      await simulateLatency();
      return disconnectDemoCRM("salesforce");
    }
  );
}

export async function disconnectHubSpot(): Promise<CRMSyncResponse> {
  return withDemoFallback(
    async () => {
      const { data } = await client.post<CRMSyncResponse>(
        "/crm/hubspot/disconnect"
      );
      return data;
    },
    async () => {
      await simulateLatency();
      return disconnectDemoCRM("hubspot");
    }
  );
}

export async function triggerCRMSync(
  payload?: CRMSyncRequest
): Promise<CRMSyncResponse> {
  return withDemoFallback(
    async () => {
      const { data } = await client.post<CRMSyncResponse>(
        "/crm/sync",
        payload || {}
      );
      return data;
    },
    async () => {
      await simulateLatency();
      return syncDemoCRM(payload);
    }
  );
}
