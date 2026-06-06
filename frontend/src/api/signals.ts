import client from "./client";
import type { PaginatedResponse } from "@/types";
import {
  getDemoSignal,
  getDemoSignalStats,
  ignoreDemoSignal,
  ingestDemoSignals,
  listDemoSignals,
} from "@/lib/demoData";
import { simulateLatency, withDemoFallback } from "@/lib/demoMode";

// ── Types ────────────────────────────────────────────────────

export interface SignalResponse {
  signal_id: string;
  org_id: string;
  platform: "reddit" | "linkedin" | "hackernews" | "github";
  content: string;
  url: string;
  author_handle: string;
  author_role: string | null;
  company: string | null;
  engagement_context: "post" | "comment";
  platform_metadata: Record<string, unknown>;
  source_timestamp: string;
  ingestion_timestamp: string;
  dedup_hash: string;
  status: "new" | "scored" | "queued" | "executed" | "ignored";
  created_at: string;
}

export interface SignalScoreResponse {
  id: string;
  signal_id: string;
  overall_score: number;
  icp_match_score: number;
  authority_score: number;
  intent_score: number;
  urgency_score: number;
  revenue_potential_score: number;
  intent_class: string | null;
  pain_point: string | null;
  buying_stage: string | null;
  competitive_mentions: string[] | null;
  scored_at: string | null;
}

export interface SignalDetailResponse extends SignalResponse {
  score: SignalScoreResponse | null;
  engagements: Array<{
    id: string;
    signal_id: string;
    action_type: string;
    content: string | null;
    performed_by: string | null;
    performed_at: string | null;
  }>;
}

export interface SignalStatsResponse {
  total: number;
  by_status: Record<string, number>;
  by_platform: Record<string, number>;
  high_score_count: number;
}

export interface SignalListParams {
  platform?: string;
  status?: string;
  intent_class?: string;
  min_score?: number;
  max_score?: number;
  date_from?: string;
  date_to?: string;
  search?: string;
  page?: number;
  page_size?: number;
}

export interface ManualIngestRequest {
  platform?: string;
  sources?: string[];
  subreddits?: string[];
  keywords?: string[];
  hn_feeds?: string[];
  github_repos?: string[];
  limit?: number;
}

// ── API Functions ────────────────────────────────────────────

export async function getSignals(
  params: SignalListParams = {}
): Promise<PaginatedResponse<SignalResponse>> {
  const queryParams = new URLSearchParams();

  if (params.platform) queryParams.set("platform", params.platform);
  if (params.status) queryParams.set("status", params.status);
  if (params.intent_class) queryParams.set("intent_class", params.intent_class);
  if (params.min_score !== undefined)
    queryParams.set("min_score", String(params.min_score));
  if (params.max_score !== undefined)
    queryParams.set("max_score", String(params.max_score));
  if (params.date_from) queryParams.set("date_from", params.date_from);
  if (params.date_to) queryParams.set("date_to", params.date_to);
  if (params.search) queryParams.set("search", params.search);
  if (params.page) queryParams.set("page", String(params.page));
  if (params.page_size) queryParams.set("page_size", String(params.page_size));

  return withDemoFallback(
    async () => {
      const { data } = await client.get<PaginatedResponse<SignalResponse>>(
        `/signals/?${queryParams.toString()}`
      );
      return data;
    },
    () => listDemoSignals(params)
  );
}

export async function getSignal(id: string): Promise<SignalDetailResponse> {
  return withDemoFallback(
    async () => {
      const { data } = await client.get<SignalDetailResponse>(
        `/signals/${id}`
      );
      return data;
    },
    () => getDemoSignal(id)
  );
}

export async function triggerIngestion(
  request: ManualIngestRequest
): Promise<void> {
  return withDemoFallback(
    async () => {
      await client.post("/signals/ingest", request);
    },
    async () => {
      await simulateLatency();
      ingestDemoSignals(request);
    }
  );
}

export async function ignoreSignal(id: string): Promise<void> {
  return withDemoFallback(
    async () => {
      await client.patch(`/signals/${id}/ignore`);
    },
    async () => {
      await simulateLatency();
      ignoreDemoSignal(id);
    }
  );
}

export async function getSignalStats(): Promise<SignalStatsResponse> {
  return withDemoFallback(
    async () => {
      const { data } = await client.get<SignalStatsResponse>(
        "/signals/stats"
      );
      return data;
    },
    () => getDemoSignalStats()
  );
}
