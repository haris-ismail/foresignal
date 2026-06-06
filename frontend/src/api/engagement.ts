import client from "./client";
import type { PaginatedResponse } from "@/types";
import {
  approveDemoEngagement,
  createDemoEngagement,
  getDemoEngagementStats,
  listDemoEngagementQueue,
  listDemoEngagements,
  recordDemoReply,
  rejectDemoEngagement,
  sendDemoEngagement,
} from "@/lib/demoData";
import { simulateLatency, withDemoFallback } from "@/lib/demoMode";

// ── Types ────────────────────────────────────────────────────

export type EngagementState =
  | "detected"
  | "scored"
  | "queued"
  | "approved"
  | "rejected"
  | "sent"
  | "awaiting_reply"
  | "escalated"
  | "done";

export type ActionType = "comment" | "dm" | "ignore";

export interface GuardrailSnapshot {
  passed: boolean;
  citation_detected: boolean;
  citation_required: string | null;
  braintrust_configured: boolean;
  eval_score: number | null;
  eval_reason: string | null;
  rubric: Record<string, number> | null;
  message_quality: number | null;
}

export interface EngagementResponse {
  engagement_id: string;
  signal_id: string;
  org_id: string;
  assigned_to: string | null;
  action_type: ActionType;
  state: EngagementState;
  content_generated: string | null;
  content_final: string | null;
  guardrail_snapshot: GuardrailSnapshot | null;
  approved_by: string | null;
  approved_at: string | null;
  sent_at: string | null;
  delivery_status: string | null;
  reply_received: boolean;
  reply_at: string | null;
  escalation_count: number;
  created_at: string;
  signal_content: string | null;
  signal_platform: string | null;
  signal_author_handle: string | null;
  signal_url: string | null;
  signal_score: number | null;
}

export interface EngagementStatsResponse {
  total: number;
  by_state: Record<string, number>;
  by_action_type: Record<string, number>;
  sent_today: number;
  reply_rate: number;
}

export interface EngagementListParams {
  state?: string;
  action_type?: string;
  page?: number;
  page_size?: number;
}

// ── API Functions ────────────────────────────────────────────

export async function getEngagementQueue(
  page: number = 1,
  pageSize: number = 20
): Promise<PaginatedResponse<EngagementResponse>> {
  return withDemoFallback(
    async () => {
      const { data } = await client.get<PaginatedResponse<EngagementResponse>>(
        `/engagement/queue?page=${page}&page_size=${pageSize}`
      );
      return data;
    },
    () => listDemoEngagementQueue(page, pageSize)
  );
}

export async function getEngagements(
  params: EngagementListParams = {}
): Promise<PaginatedResponse<EngagementResponse>> {
  const queryParams = new URLSearchParams();

  if (params.state) queryParams.set("state", params.state);
  if (params.action_type) queryParams.set("action_type", params.action_type);
  if (params.page) queryParams.set("page", String(params.page));
  if (params.page_size) queryParams.set("page_size", String(params.page_size));

  return withDemoFallback(
    async () => {
      const { data } = await client.get<PaginatedResponse<EngagementResponse>>(
        `/engagement/?${queryParams.toString()}`
      );
      return data;
    },
    () => listDemoEngagements(params)
  );
}

export async function createEngagement(
  signalId: string
): Promise<EngagementResponse> {
  return withDemoFallback(
    async () => {
      const { data } = await client.post<EngagementResponse>("/engagement/", {
        signal_id: signalId,
      });
      return data;
    },
    async () => {
      await simulateLatency();
      return createDemoEngagement(signalId);
    }
  );
}

export async function approveEngagement(
  id: string,
  contentFinal?: string
): Promise<EngagementResponse> {
  return withDemoFallback(
    async () => {
      const { data } = await client.patch<EngagementResponse>(
        `/engagement/${id}/approve`,
        { content_final: contentFinal || null }
      );
      return data;
    },
    async () => {
      await simulateLatency();
      return approveDemoEngagement(id, contentFinal);
    }
  );
}

export async function rejectEngagement(
  id: string,
  reason?: string
): Promise<EngagementResponse> {
  return withDemoFallback(
    async () => {
      const { data } = await client.patch<EngagementResponse>(
        `/engagement/${id}/reject`,
        { reason: reason || null }
      );
      return data;
    },
    async () => {
      await simulateLatency();
      return rejectDemoEngagement(id);
    }
  );
}

export async function sendEngagement(
  id: string
): Promise<EngagementResponse> {
  return withDemoFallback(
    async () => {
      const { data } = await client.post<EngagementResponse>(
        `/engagement/${id}/send`
      );
      return data;
    },
    async () => {
      await simulateLatency();
      return sendDemoEngagement(id);
    }
  );
}

export async function recordReply(
  id: string
): Promise<EngagementResponse> {
  return withDemoFallback(
    async () => {
      const { data } = await client.patch<EngagementResponse>(
        `/engagement/${id}/reply`
      );
      return data;
    },
    async () => {
      await simulateLatency();
      return recordDemoReply(id);
    }
  );
}

export async function getEngagementStats(): Promise<EngagementStatsResponse> {
  return withDemoFallback(
    async () => {
      const { data } = await client.get<EngagementStatsResponse>(
        "/engagement/stats"
      );
      return data;
    },
    () => getDemoEngagementStats()
  );
}
