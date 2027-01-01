import { ApiHttpError, clearStaleAuthToken, getAuthToken, normalizeBaseUrl } from "./client";
import { AccountPayload, CustomZone, PermitPlan, PermitRecord, SpeciesId } from "../types";

export { ApiHttpError };

export type HistWindowKey = "2y" | "5y" | "10y";

export interface HistoricalWindowBand {
  pct: number;
  low?: number;
  high?: number;
  spread?: number;
  years?: number;
  n_years?: number;
}

export interface ForecastDriftPoint {
  issued_date: string;
  suitability_pct: number;
  days_before_today?: number;
  lead_days?: number;
  is_observed_anchor?: boolean;
  uncertainty_pct?: number | null;
  confidence_level?: "alta" | "media" | "baja" | null;
}

export interface ForecastDriftTarget {
  target_date: string;
  day?: number;
  weekday?: string;
  day_offset?: number | null;
  current_pct?: number;
  motor_pct?: number;
  historical_pct?: number;
  uncertainty_pct?: number | null;
  band_low_pct?: number | null;
  band_high_pct?: number | null;
  confidence_level?: "alta" | "media" | "baja" | null;
  confidence_label?: string | null;
  delta_pct?: number | null;
  delta_span_days?: number | null;
  trend?: "subiendo" | "bajando" | "estable" | "sin_historial" | string | null;
  off_season?: boolean;
  model_version?: string | null;
  delta_from_oldest_pct?: number | null;
  oldest_days_ago?: number;
  delta_from_yesterday_pct?: number | null;
  points: ForecastDriftPoint[];
}

export interface ForecastConfidenceSummary {
  has_confidence?: boolean;
  level?: string;
  label?: string;
  detail?: string;
  avg_uncertainty_pct?: number;
  window_days_in_month?: number;
}

export interface ForecastDriftResponse {
  available?: boolean;
  gated_plan?: boolean;
  has_history?: boolean;
  issued_today?: string;
  targets?: ForecastDriftTarget[];
}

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
  day_offset?: number | null;
  suitability_pct: number;
  historical_pct?: number;
  historical_by_window?: Partial<Record<HistWindowKey, HistoricalWindowBand>>;
  motor_pct?: number | null;
  confidence_level?: "alta" | "media" | "baja" | null;
  confidence_label?: string | null;
  uncertainty_pct?: number | null;
  band_low_pct?: number | null;
  band_high_pct?: number | null;
  rating: "optimo" | "favorable" | "bajo" | string;
  precip_mm: number;
  scenario: string;
  is_forecast: boolean;
  is_historical: boolean;
  is_today: boolean;
  /** Día de la semana en que no se puede coger setas (lunes y martes en La Rioja) */
  closed?: boolean;
  closed_text?: string;
  off_season?: boolean;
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
  plan_tier?: string;
  historical_windows_meta?: {
    year_ranges?: Partial<Record<HistWindowKey, string>>;
  } | null;
  year: number;
  month: number;
  month_name_es: string;
  today: string;
  total_month_kg?: number;
  total_season_kg?: number;
  days: CalendarDay[];
  best_days: string[];
  forecast_unavailable?: boolean;
  recommendation: string;
  forecast_confidence_summary?: ForecastConfidenceSummary;
  forecast_drift?: ForecastDriftResponse;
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
  daily_quota_kg?: number | null;
  notes?: string;
}

/** El PDF o la foto del permiso, tal como lo da el selector de archivos del teléfono */
export interface PermitDocument {
  uri: string;
  name: string;
  type: string;
}

export interface CreatePermitResponse extends AccountPayload {
  permit: PermitRecord;
}

async function requestJson<T>(
  baseUrl: string,
  path: string,
  init?: RequestInit,
  timeoutMs = 25000,
  allowAuthRetry = true
): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  const cleanBase = normalizeBaseUrl(baseUrl);
  const token = getAuthToken();
  const isReadGet = !init?.method || init.method.toUpperCase() === "GET";
  try {
    const authHeaders: Record<string, string> = token
      ? { Authorization: `Bearer ${token}` }
      : {};
    const bodyHeaders: Record<string, string> =
      init?.body != null && !(init.body instanceof FormData) ? { "Content-Type": "application/json" } : {};
    const resp = await fetch(`${cleanBase}${path}`, {
      ...init,
      signal: controller.signal,
      headers: {
        ...bodyHeaders,
        ...authHeaders,
        ...(init?.headers || {}),
      },
    });
    if (resp.status === 401 && token && isReadGet && allowAuthRetry) {
      await clearStaleAuthToken();
      return requestJson<T>(baseUrl, path, init, timeoutMs, false);
    }
    const text = await resp.text();
    let data: Record<string, unknown> = {};
    if (text) {
      try {
        data = JSON.parse(text) as Record<string, unknown>;
      } catch {
        data = { error: text };
      }
    }
    if (!resp.ok) {
      const msg = typeof data.error === "string" ? data.error : `HTTP ${resp.status}`;
      const code = typeof data.code === "string" ? data.code : undefined;
      throw new ApiHttpError(msg, resp.status, code);
    }
    return data as T;
  } catch (err: any) {
    if (err instanceof ApiHttpError) throw err;
    if (err?.name === "AbortError") {
      throw new Error("El calendario tardó demasiado en responder. Pulsa Reintentar.");
    }
    const rawMsg = String(err?.message || "");
    if (/failed to fetch|network request failed|load failed/i.test(rawMsg)) {
      throw new Error(
        `No se pudo conectar con el servidor (${cleanBase}). Revisa tu conexión o la URL en Cuenta.`
      );
    }
    throw err;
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
    35000
  );
}

export async function createPermit(
  baseUrl: string,
  payload: CreatePermitPayload,
  doc?: PermitDocument | null
): Promise<CreatePermitResponse> {
  if (doc) {
    const form = new FormData();
    Object.entries(payload).forEach(([k, v]) => form.append(k, String(v ?? "")));
    form.append("document", doc as unknown as Blob);
    return requestJson<CreatePermitResponse>(baseUrl, "/api/account/permits", { method: "POST", body: form }, 60000);
  }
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
            : null,
        notes: (payload.notes || "").trim(),
      }),
    },
    12000
  );
}

export async function attachPermitDocument(baseUrl: string, id: string, doc: PermitDocument): Promise<CreatePermitResponse> {
  const form = new FormData();
  form.append("document", doc as unknown as Blob);
  return requestJson<CreatePermitResponse>(
    baseUrl,
    `/api/account/permits/${encodeURIComponent(id)}/document`,
    { method: "POST", body: form },
    60000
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

export interface WeekendZone {
  zone_id: string;
  zone_name: string;
  level: string;
  level_label: string;
  species: string | null;
  species_name: string;
  trial: boolean;
  compared: string;
  others: string[];
  access: string;
  warnings: string[];
  from_forecast?: boolean;
  studio_url: string;
  permit: { where: string; url: string; plan?: PermitPlan | null } | null;
}

export interface WeekendResponse {
  title: string;
  days: string[];
  zones: WeekendZone[];
  in_season: boolean;
  from_forecast: boolean;
  next_season: { species_name: string; month: string } | null;
}

/** La primera vez del día el servidor mira todas las comarcas: puede tardar */
export async function getWeekend(baseUrl: string): Promise<WeekendResponse> {
  return requestJson<WeekendResponse>(baseUrl, "/api/weekend", undefined, 60000);
}
