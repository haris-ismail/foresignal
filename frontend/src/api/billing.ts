import client from "./client";
import {
  getDemoInvoices,
  getDemoPlanInfo,
  upgradeDemoPlan,
} from "@/lib/demoData";
import { simulateLatency, withDemoFallback } from "@/lib/demoMode";

// ── Types ────────────────────────────────────────────────────

export interface PlanLimits {
  signals_per_month: number;
  max_users: number;
  crm_write: boolean;
  autonomous_dm: boolean;
  analytics_full: boolean;
  api_access: boolean;
}

export interface PlanInfoResponse {
  plan: "starter" | "growth" | "pro";
  plan_id: string | null;
  org_name: string;
  org_id: string;
  signal_count_month: number;
  price: number;
  limits: PlanLimits;
  usage_percentage: number;
}

export interface UpgradeRequest {
  plan: "growth" | "pro";
}

export interface UpgradeResponse {
  previous_plan: string;
  new_plan: string;
  price: number;
  limits: PlanLimits;
}

export interface InvoiceItem {
  id: string;
  date: string;
  amount: number;
  status: string;
  plan: string;
}

// ── API Functions ────────────────────────────────────────────

export async function getPlanInfo(): Promise<PlanInfoResponse> {
  return withDemoFallback(
    async () => {
      const { data } = await client.get<PlanInfoResponse>("/billing/plan");
      return data;
    },
    () => getDemoPlanInfo()
  );
}

export async function upgradePlan(
  payload: UpgradeRequest
): Promise<UpgradeResponse> {
  return withDemoFallback(
    async () => {
      const { data } = await client.post<UpgradeResponse>(
        "/billing/upgrade",
        payload
      );
      return data;
    },
    async () => {
      await simulateLatency();
      return upgradeDemoPlan(payload.plan);
    }
  );
}

export async function getInvoices(): Promise<InvoiceItem[]> {
  return withDemoFallback(
    async () => {
      const { data } = await client.get<InvoiceItem[]>("/billing/invoices");
      return data;
    },
    () => getDemoInvoices()
  );
}
