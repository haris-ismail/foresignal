import client from "@/api/client";
import type {
  IntelligenceHeatmapItem,
  IntelligenceOverview,
  IntelligenceSignalCard,
  IntegrationsStatusResponse,
  NetworkOverview,
  Playbook,
  ProspectMemoryResponse,
} from "@/types";

export async function getIntelligenceOverview(): Promise<IntelligenceOverview> {
  const { data } = await client.get<IntelligenceOverview>("/intelligence/overview");
  return data;
}

export async function getSignalReceipts(limit: number = 20): Promise<IntelligenceSignalCard[]> {
  const { data } = await client.get<{ items: IntelligenceSignalCard[] }>(
    "/intelligence/receipts",
    { params: { limit } },
  );
  return data.items;
}

export async function getIntelligenceHeatmap(): Promise<IntelligenceHeatmapItem[]> {
  const { data } = await client.get<{ items: IntelligenceHeatmapItem[] }>(
    "/intelligence/heatmap",
  );
  return data.items;
}

export async function getIntegrationStatuses(): Promise<IntegrationsStatusResponse> {
  const { data } = await client.get<IntegrationsStatusResponse>("/integrations/status");
  return data;
}

// ── Playbooks ───────────────────────────────────────────────

export async function getPlaybooks(): Promise<Playbook[]> {
  const { data } = await client.get<{ items: Playbook[] }>("/playbooks/");
  return data.items;
}

export interface PlaybookRunRecord {
  id: string;
  playbook_id: string;
  signal_id: string | null;
  state: string;
  current_step: number;
  execution_log: Array<Record<string, unknown>>;
  workflow_id: string | null;
  started_at: string | null;
  completed_at: string | null;
}

export async function getPlaybookRuns(limit: number = 25): Promise<PlaybookRunRecord[]> {
  const { data } = await client.get<{ items: PlaybookRunRecord[] }>(
    "/playbooks/runs",
    { params: { limit } },
  );
  return data.items;
}

export interface PlaybookCreatePayload {
  name: string;
  description?: string | null;
  trigger_type: string;
  trigger_config?: Record<string, unknown> | null;
  action_sequence: Array<Record<string, unknown>>;
  max_runs_per_day?: number;
  require_human_approval?: boolean;
  enabled?: boolean;
}

export interface PlaybookUpdatePayload {
  name?: string;
  description?: string | null;
  trigger_type?: string;
  trigger_config?: Record<string, unknown> | null;
  action_sequence?: Array<Record<string, unknown>>;
  max_runs_per_day?: number;
  require_human_approval?: boolean;
  enabled?: boolean;
}

export async function createPlaybook(payload: PlaybookCreatePayload): Promise<Playbook> {
  const { data } = await client.post<Playbook>("/playbooks/", payload);
  return data;
}

export async function updatePlaybook(id: string, payload: PlaybookUpdatePayload): Promise<Playbook> {
  const { data } = await client.patch<Playbook>(`/playbooks/${id}`, payload);
  return data;
}

export async function deletePlaybook(id: string): Promise<void> {
  await client.delete(`/playbooks/${id}`);
}

export async function simulatePlaybook(id: string): Promise<Record<string, unknown>> {
  const { data } = await client.post<Record<string, unknown>>(`/playbooks/${id}/simulate`);
  return data;
}

// ── Network + Prospect Memory ──────────────────────────────

export async function getNetworkOverview(): Promise<NetworkOverview> {
  const { data } = await client.get<NetworkOverview>("/network/overview");
  return data;
}

export async function getProspectMemory(
  prospectId: string,
  query?: string,
): Promise<ProspectMemoryResponse> {
  const { data } = await client.get<ProspectMemoryResponse>(
    `/network/prospects/${prospectId}/memory`,
    { params: query ? { q: query } : {} },
  );
  return data;
}

export interface ProspectMemoryCreatePayload {
  memory_type?: string;
  content: string;
  context?: Record<string, unknown> | null;
}

export async function createProspectMemory(
  prospectId: string,
  payload: ProspectMemoryCreatePayload,
): Promise<Record<string, unknown>> {
  const { data } = await client.post<Record<string, unknown>>(
    `/network/prospects/${prospectId}/memory`,
    payload,
  );
  return data;
}
