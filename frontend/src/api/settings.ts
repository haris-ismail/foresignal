import client from "./client";
import type { Organization, OrgUpdateRequest } from "@/types";

// ── API Functions ────────────────────────────────────────────
//
// Org config is intentionally NOT wrapped in withDemoFallback: silently
// falling back to localStorage made a failed save look like "saved
// successfully" and hydrated the form from stale demo data. Let real
// backend errors propagate so the UI can surface them honestly.

export async function getOrganization(): Promise<Organization> {
  const { data } = await client.get<Organization>("/org/");
  return data;
}

export async function updateOrganization(
  payload: OrgUpdateRequest
): Promise<Organization> {
  const { data } = await client.patch<Organization>("/org/", payload);
  return data;
}
