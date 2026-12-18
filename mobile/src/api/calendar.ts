import { normalizeBaseUrl } from "./client";
import { AccountPayload, CustomZone, PermitRecord, SpeciesId } from "../types";

export interface CalendarHarvestItem {
  id?: string;
  date?: string;
  species?: string;
  kg?: number;
  zone?: string;
  notes?: string;
  lon?: number | null;
  lat?: number | null;
}

export interface CalendarDay {
  date: string;
  day: number;
  weekday: string;
  suitability_pct: number;
  rating: "optimo" | "favorable" | "bajo" | string;
  precip_mm: number;
  scenario: string;
  is_forecast: boolean;
  is_historical: boolean;
  is_today: boolean;
  target_lon?: number;
  target_lat?: number;
  target_elev_m?: number;
  best_lon?: number;
  best_lat?: number;
  studio_url?: string;
  harvests?: CalendarHarvestItem[];
  harvests_kg?: number;
  has_find?: boolean;
}

export interface MonthlyCalendarResponse {
  zone_id: string;
  base_zone_id: string;
  custom_zone?: CustomZone | null;
  zone_name: string;
  species: SpeciesId;
  species_name: string;
  metric_description?: string;
  year: number;
  month: number;
  month_name_es: string;
  today: string;
  total_month_kg?: number;
  total_season_kg?: number;
  days: CalendarDay[];
  best_days: string[];
  recommendation: string;
}

export interface MonthlyCalendarParams {
  zone: string;
  species: SpeciesId;
  year: number;
  month: number;
  live?: boolean;
}

export interface CreatePermitPayload {
  coto_name: string;
  municipality?: string;
  holder_name?: string;
  code: string;
  valid_from?: string;
  valid_to?: string;
  daily_quota_kg?: number;
  notes?: string;
}

export interface CreatePermitResponse extends AccountPayload {
  permit: PermitRecord;
}

async function requestJson<T>(
  baseUrl: string,
  path: string,
  init?: RequestInit,
  timeoutMs = 18000
): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const resp = await fetch(`${normalizeBaseUrl(baseUrl)}${path}`, {
      ...init,
      signal: controller.signal,
      headers: {
        "Content-Type": "application/json",
        ...(init?.headers || {}),
      },
    });
    const data = await resp.json();
    if (!resp.ok) {
      throw new Error(data?.error || `HTTP ${resp.status}`);
    }
    return data as T;
  } finally {
    clearTimeout(timer);
  }
}

export async function getMonthlyCalendar(
  baseUrl: string,
  params: MonthlyCalendarParams
): Promise<MonthlyCalendarResponse> {
  const qs = new URLSearchParams({
    zone: params.zone,
    species: params.species,
    year: String(params.year),
    month: String(params.month),
    live: params.live === false ? "false" : "true",
  });
  return requestJson<MonthlyCalendarResponse>(
    baseUrl,
    `/api/account/calendar?${qs.toString()}`,
    undefined,
    24000
  );
}

export async function createPermit(
  baseUrl: string,
  payload: CreatePermitPayload
): Promise<CreatePermitResponse> {
  return requestJson<CreatePermitResponse>(
    baseUrl,
    "/api/account/permits",
    {
      method: "POST",
      body: JSON.stringify({
        coto_name: payload.coto_name.trim(),
        municipality: (payload.municipality || "").trim(),
        holder_name: (payload.holder_name || "").trim(),
        code: payload.code.trim(),
        valid_from: (payload.valid_from || "").trim(),
        valid_to: (payload.valid_to || "").trim(),
        daily_quota_kg:
          payload.daily_quota_kg != null && Number.isFinite(payload.daily_quota_kg)
            ? payload.daily_quota_kg
            : 5,
        notes: (payload.notes || "").trim(),
      }),
    },
    12000
  );
}

export async function deletePermit(
  baseUrl: string,
  id: string
): Promise<AccountPayload> {
  return requestJson<AccountPayload>(
    baseUrl,
    `/api/account/permits/${encodeURIComponent(id)}`,
    { method: "DELETE" },
    12000
  );
}
