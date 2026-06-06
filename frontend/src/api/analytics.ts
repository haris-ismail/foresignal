import client from "./client";
import type {
  DashboardMetrics,
  FunnelStage,
  ModelPerformance,
  PlatformBreakdown,
  ScoreDistribution,
  RevenueByType,
  RevenueOutcome,
  OutcomeCreateRequest,
  PaginatedResponse,
} from "@/types";
import {
  createDemoOutcome,
  getDemoDashboardMetrics,
  getDemoFunnel,
  getDemoModelPerformance,
  getDemoPlatformBreakdown,
  getDemoRevenueByType,
  getDemoScoreDistribution,
  listDemoOutcomes,
} from "@/lib/demoData";
import { simulateLatency, withDemoFallback } from "@/lib/demoMode";

export async function getDashboardMetrics(): Promise<DashboardMetrics> {
  return withDemoFallback(
    async () => {
      const { data } = await client.get<DashboardMetrics>(
        "/analytics/dashboard"
      );
      return data;
    },
    () => getDemoDashboardMetrics()
  );
}

export async function getFunnel(days?: number): Promise<FunnelStage[]> {
  const params = days ? { days } : {};
  return withDemoFallback(
    async () => {
      const { data } = await client.get<FunnelStage[]>("/analytics/funnel", {
        params,
      });
      return data;
    },
    () => getDemoFunnel()
  );
}

export async function getPlatformBreakdown(
  days?: number
): Promise<PlatformBreakdown[]> {
  const params = days ? { days } : {};
  return withDemoFallback(
    async () => {
      const { data } = await client.get<PlatformBreakdown[]>(
        "/analytics/platforms",
        { params }
      );
      return data;
    },
    () => getDemoPlatformBreakdown()
  );
}

export async function getScoreDistribution(): Promise<ScoreDistribution[]> {
  return withDemoFallback(
    async () => {
      const { data } = await client.get<ScoreDistribution[]>(
        "/analytics/score-distribution"
      );
      return data;
    },
    () => getDemoScoreDistribution()
  );
}

export async function getRevenueByType(
  days?: number
): Promise<RevenueByType[]> {
  const params = days ? { days } : {};
  return withDemoFallback(
    async () => {
      const { data } = await client.get<RevenueByType[]>(
        "/analytics/revenue-by-type",
        { params }
      );
      return data;
    },
    () => getDemoRevenueByType()
  );
}

export async function getModelPerformance(): Promise<ModelPerformance> {
  return withDemoFallback(
    async () => {
      const { data } = await client.get<ModelPerformance>(
        "/analytics/model-performance"
      );
      return data;
    },
    () => getDemoModelPerformance()
  );
}

export async function createOutcome(
  payload: OutcomeCreateRequest
): Promise<RevenueOutcome> {
  return withDemoFallback(
    async () => {
      const { data } = await client.post<RevenueOutcome>(
        "/analytics/outcomes",
        payload
      );
      return data;
    },
    async () => {
      await simulateLatency();
      return createDemoOutcome({
        ...payload,
        crm_platform:
          payload.crm_platform === "salesforce" || payload.crm_platform === "hubspot"
            ? payload.crm_platform
            : undefined,
        closed_status:
          payload.closed_status === "open" ||
          payload.closed_status === "won" ||
          payload.closed_status === "lost"
            ? payload.closed_status
            : undefined,
      });
    }
  );
}

export async function getOutcomes(
  page: number = 1,
  pageSize: number = 20
): Promise<PaginatedResponse<RevenueOutcome>> {
  return withDemoFallback(
    async () => {
      const { data } = await client.get<PaginatedResponse<RevenueOutcome>>(
        "/analytics/outcomes",
        { params: { page, page_size: pageSize } }
      );
      return data;
    },
    () => listDemoOutcomes(page, pageSize)
  );
}
