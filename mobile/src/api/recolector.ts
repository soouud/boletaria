import { AccountPayload, PermitPlan, SpeciesId } from "../types";
import { getAuthToken, normalizeBaseUrl } from "./client";

export interface RecolectorQuota {
  plan?: string;
  plan_label?: string;
  unlimited?: boolean;
  used?: number;
  limit?: number | null;
  remaining?: number | null;
  vision_access?: string;
}

export interface RecolectorStatusResponse {
  status: string;
  assistant_name: string;
  user_name?: string;
  mode?: string;
  llm_provider?: string;
  favorite_zone?: string;
  favorite_species?: SpeciesId | string;
  custom_zones?: Array<Record<string, unknown>>;
  quota?: RecolectorQuota;
  vision?: {
    access?: string;
    consumes_chat_quota?: boolean;
    available?: boolean;
    policy_note?: string;
  };
  presets?: Array<Record<string, unknown>>;
  safety_notice?: string;
}

export interface RecolectorPermitAccess {
  status?: string;
  can_access?: boolean;
  label_es?: string;
  detail_es?: string;
}

export interface RecolectorMapAction {
  rank?: number;
  type?: string;
  label?: string;
  zone_id?: string;
  zone_name?: string;
  lat: number;
  lon: number;
  elev_m?: number;
  suitability_pct?: number;
  host_label?: string;
  municipality?: string;
  legal_label?: string;
  permit_access?: RecolectorPermitAccess | null;
  date?: string;
  species?: string;
  scenario?: string;
  live?: boolean;
  studio_url?: string;
}

export interface RecolectorChatBody {
  message: string;
  zone: string;
  species: SpeciesId | string;
  date: string;
  scenario: string;
  live: boolean;
  action?: string;
  preset?: string;
  lon?: number;
  lat?: number;
  /** `memory` of the last answer in this conversation, sent back as it came */
  memory?: Record<string, unknown>;
}

export interface RecolectorChatResponse {
  reply: string;
  memory?: Record<string, unknown>;
  preset_id?: string | null;
  intent?: string;
  structured_highlights?: unknown;
  top_sectors?: Array<Record<string, unknown>>;
  map_actions?: RecolectorMapAction[];
  recommended_spot?: RecolectorMapAction | null;
  recommended_point?: RecolectorMapAction | null;
  studio_url?: string;
  permit_upload_action?: {
    type?: string;
    label?: string;
    url?: string;
    note?: string;
  } | null;
  permit_plans?: PermitPlan[];
  context_summary?: {
    zone_id?: string;
    zone_name?: string;
    date?: string;
    species?: string;
    species_name?: string;
    max_suitability_pct?: number;
    rain_25d_mm?: number;
    soil_temp_c?: number;
  };
  guardrails_triggered?: string[];
  safety_notice?: string;
  provider?: string;
  cached?: boolean;
  quota?: RecolectorQuota;
}

export interface RecolectorDailyBriefBody {
  zone: string;
  species: SpeciesId | string;
  date: string;
  scenario: string;
  live: boolean;
  lon?: number;
  lat?: number;
}

export interface RecolectorDailyBriefResponse {
  brief_id?: string;
  title?: string;
  zone_id?: string;
  zone_name?: string;
  date?: string;
  weekday_es?: string;
  species?: string;
  species_name?: string;
  species_common_name?: string;
  scenario?: string;
  weather_source?: string;
  verdict?: string;
  verdict_label?: string;
  metrics?: {
    max_suitability_pct?: number;
    mean_suitability_pct?: number;
    optimal_harvestable_ha?: number;
    rain_25d_mm?: number;
    soil_temp_c?: number;
    soil_moisture?: number;
  };
  sections?: {
    estado_brotacion?: string;
    meteo_y_suelo?: string;
    ventana_dias?: string;
    normativa_cotos?: string;
    estrategia_campo?: string;
  };
  top_sectors?: Array<Record<string, unknown>>;
  map_actions?: RecolectorMapAction[];
  recommended_spot?: RecolectorMapAction | null;
  recommended_point?: RecolectorMapAction | null;
  studio_url?: string;
  summary_markdown?: string;
  safety_notice?: string;
  provider?: string;
  cached?: boolean;
  quota?: RecolectorQuota;
}

export interface RecolectorVisionCandidate {
  slug?: string;
  scientific_name?: string;
  species?: string;
  common_name?: string;
  category?: string;
  is_dangerous?: boolean;
  confidence_pct: number;
  field_hint?: string;
  mc_std_pct?: number;
}

export interface RecolectorVisionResponse {
  status?: string;
  image_meta?: { width: number; height: number; format: string };
  vision_backend?: string;
  model_name?: string;
  model_version?: string;
  warning?: string;
  vision_access?: string;
  consumes_chat_quota?: boolean;
  vision_scans_today?: number;
  top_prediction?: RecolectorVisionCandidate;
  top_candidates: RecolectorVisionCandidate[];
  reliability_pct?: number;
  abstained?: boolean;
  safety_veto_triggered?: boolean;
  danger_probability_pct?: number;
  safety_alert?: boolean;
  expert_summary?: string;
  safety_notice?: string;
  quota?: RecolectorQuota;
  saved_image_id?: string | null;
  image_url?: string | null;
}

export interface AnalyzeVisionPhotoParams {
  uri: string;
  fileName?: string | null;
  mimeType?: string | null;
  zone: string;
  species: SpeciesId | string;
  date?: string;
}

export interface StoredVisionImage {
  id: string;
  image_url: string;
  uploaded_at?: string;
  created_at?: string;
  zone?: string;
  species_context?: string;
  target_date?: string;
  model_name?: string;
  model_version?: string;
  vision_backend?: string;
  reliability_pct?: number;
  top_candidates: RecolectorVisionCandidate[];
  expert_summary?: string;
  safety_alert?: boolean;
  warning?: string;
}

export interface ResolvedJumpPoint {
  lon: number;
  lat: number;
  zoneId?: string;
  date?: string;
  spot?: RecolectorMapAction;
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
    const token = getAuthToken();
    const authHeaders: Record<string, string> = token
      ? { Authorization: `Bearer ${token}` }
      : {};
    const resp = await fetch(`${normalizeBaseUrl(baseUrl)}${path}`, {
      ...init,
      signal: controller.signal,
      headers: {
        "Content-Type": "application/json",
        ...authHeaders,
        ...(init?.headers || {}),
      },
    });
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
      throw new Error(msg);
    }
    return data as T;
  } finally {
    clearTimeout(timer);
  }
}

export function resolveApiMediaUrl(baseUrl: string, pathOrUrl?: string | null): string | null {
  if (!pathOrUrl) return null;
  if (/^https?:\/\//i.test(pathOrUrl) || pathOrUrl.startsWith("file://") || pathOrUrl.startsWith("data:")) {
    return pathOrUrl;
  }
  const cleanBase = normalizeBaseUrl(baseUrl);
  const cleanPath = pathOrUrl.startsWith("/") ? pathOrUrl : `/${pathOrUrl}`;
  return `${cleanBase}${cleanPath}`;
}

export function parseStudioUrlCoords(studioUrl?: string | null): { lon: number; lat: number; zoneId?: string; date?: string } | null {
  if (!studioUrl) return null;
  const qIdx = studioUrl.indexOf("?");
  if (qIdx < 0) return null;
  const params = new URLSearchParams(studioUrl.slice(qIdx + 1));
  const rawLon = params.get("lon");
  const rawLat = params.get("lat");
  if (!rawLon || !rawLat) return null;
  const lon = Number(rawLon);
  const lat = Number(rawLat);
  if (!Number.isFinite(lon) || !Number.isFinite(lat)) return null;
  const zoneId = params.get("zone") || undefined;
  const date = params.get("date") || undefined;
  return { lon, lat, zoneId, date };
}

export function extractJumpPoint(payload: {
  recommended_spot?: RecolectorMapAction | null;
  recommended_point?: RecolectorMapAction | null;
  map_actions?: RecolectorMapAction[];
  studio_url?: string;
}): ResolvedJumpPoint | null {
  const spot =
    payload.recommended_spot ||
    payload.recommended_point ||
    (Array.isArray(payload.map_actions) && payload.map_actions.length > 0 ? payload.map_actions[0] : null);

  if (spot && Number.isFinite(Number(spot.lon)) && Number.isFinite(Number(spot.lat))) {
    const parsedUrl = parseStudioUrlCoords(spot.studio_url);
    return {
      lon: Number(spot.lon),
      lat: Number(spot.lat),
      zoneId: spot.zone_id || parsedUrl?.zoneId,
      date: spot.date || parsedUrl?.date,
      spot,
    };
  }

  const fromUrl = parseStudioUrlCoords(spot?.studio_url || payload.studio_url);
  if (fromUrl) {
    return {
      lon: fromUrl.lon,
      lat: fromUrl.lat,
      zoneId: fromUrl.zoneId,
      date: fromUrl.date,
      spot: spot || undefined,
    };
  }
  return null;
}

export function getCandidateSpeciesLabel(candidate: RecolectorVisionCandidate): string {
  return (candidate.scientific_name || candidate.species || "Especie sin determinar").trim();
}

export async function getRecolectorStatus(baseUrl: string): Promise<RecolectorStatusResponse> {
  return requestJson<RecolectorStatusResponse>(baseUrl, "/api/recolector/status", { method: "GET" }, 10000);
}

export async function sendRecolectorChat(
  baseUrl: string,
  body: RecolectorChatBody
): Promise<RecolectorChatResponse> {
  const preset = body.preset || body.action || undefined;
  const payload: Record<string, unknown> = {
    message: body.message,
    zone: body.zone,
    species: body.species,
    date: body.date,
    scenario: body.scenario,
    live: body.live,
  };
  if (preset) {
    payload.preset = preset;
  }
  if (body.action) {
    payload.action = body.action;
  }
  if (typeof body.lon === "number" && Number.isFinite(body.lon)) {
    payload.lon = body.lon;
  }
  if (typeof body.lat === "number" && Number.isFinite(body.lat)) {
    payload.lat = body.lat;
  }
  if (body.memory && typeof body.memory === "object") {
    payload.memory = body.memory;
  }
  return requestJson<RecolectorChatResponse>(
    baseUrl,
    "/api/recolector/chat",
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
    25000
  );
}

export async function requestDailyBrief(
  baseUrl: string,
  body: RecolectorDailyBriefBody
): Promise<RecolectorDailyBriefResponse> {
  const payload: Record<string, unknown> = {
    zone: body.zone,
    species: body.species,
    date: body.date,
    scenario: body.scenario,
    live: body.live,
  };
  if (typeof body.lon === "number" && Number.isFinite(body.lon)) {
    payload.lon = body.lon;
  }
  if (typeof body.lat === "number" && Number.isFinite(body.lat)) {
    payload.lat = body.lat;
  }
  return requestJson<RecolectorDailyBriefResponse>(
    baseUrl,
    "/api/recolector/daily-brief",
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
    25000
  );
}

export async function analyzeVisionPhoto(
  baseUrl: string,
  params: AnalyzeVisionPhotoParams
): Promise<RecolectorVisionResponse> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 45000);

  try {
    const formData = new FormData();
    const safeName = params.fileName?.trim() || "campo.jpg";
    const safeType = params.mimeType?.trim() || "image/jpeg";

    // React Native multipart file object — do NOT manually set Content-Type so RN injects boundary
    formData.append("file", {
      uri: params.uri,
      name: safeName,
      type: safeType,
    } as unknown as Blob);

    if (params.zone) {
      formData.append("zone", params.zone);
    }
    if (params.species) {
      formData.append("species", params.species);
    }
    if (params.date) {
      formData.append("date", params.date);
    }

    const token = getAuthToken();
    const headers: Record<string, string> = token
      ? { Authorization: `Bearer ${token}` }
      : {};

    const resp = await fetch(`${normalizeBaseUrl(baseUrl)}/api/recolector/vision`, {
      method: "POST",
      headers,
      body: formData,
      signal: controller.signal,
    });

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
      throw new Error(msg);
    }
    return data as unknown as RecolectorVisionResponse;
  } finally {
    clearTimeout(timer);
  }
}

export async function listVisionImages(baseUrl: string): Promise<StoredVisionImage[]> {
  const res = await requestJson<{ vision_images?: StoredVisionImage[] }>(
    baseUrl,
    "/api/account/images",
    { method: "GET" },
    12000
  );
  return Array.isArray(res.vision_images) ? res.vision_images : [];
}

export async function deleteVisionImage(baseUrl: string, id: string): Promise<AccountPayload> {
  return requestJson<AccountPayload>(
    baseUrl,
    `/api/account/images/${encodeURIComponent(id)}`,
    { method: "DELETE" },
    12000
  );
}
