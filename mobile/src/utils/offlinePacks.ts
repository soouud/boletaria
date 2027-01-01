import AsyncStorage from "@react-native-async-storage/async-storage";
import { getAuthToken } from "../api/client";
import {
  BaseZoneId,
  ForecastResponse,
  ImprovingSectorsResponse,
  SPECIES_OPTIONS,
  SpeciesId,
  SummaryResponse,
} from "../types";

const OFFLINE_INDEX_KEY = "boletaria_offline_packs_index_v1";
const OFFLINE_DATA_PREFIX = "boletaria_offline_pack_data_v1_";

export interface OfflinePackSpec {
  zoneId: BaseZoneId;
  name: string;
  shortName: string;
  estimatedMb: number;
  areaLabel: string;
}

export const OFFLINE_SCOPE_NOTE =
  "Datos +10d y cotos sin conexión; cartografía base requiere carga previa.";

export const OFFLINE_PACK_SPECS: OfflinePackSpec[] = [
  {
    zoneId: "guadarrama_lozoya",
    name: "Valle del Lozoya – Morcuera – Canencia",
    shortName: "Lozoya–Morcuera",
    estimatedMb: 14.8,
    areaLabel: "Datos +10d y cotos · 6 especies (cartografía base requiere carga previa)",
  },
  {
    zoneId: "alto_guadarrama",
    name: "Alto Guadarrama – Navacerrada",
    shortName: "Alto Guadarrama",
    estimatedMb: 13.2,
    areaLabel: "Datos +10d y cotos · 6 especies (cartografía base requiere carga previa)",
  },
  {
    zoneId: "sierra_rincon",
    name: "Sierra del Rincón – Montejo",
    shortName: "Sierra del Rincón",
    estimatedMb: 11.6,
    areaLabel: "Datos +10d y cotos · 6 especies (cartografía base requiere carga previa)",
  },
  {
    zoneId: "sierra_oeste",
    name: "Sierra Oeste – Cenicientos",
    shortName: "Sierra Oeste",
    estimatedMb: 12.4,
    areaLabel: "Datos +10d y cotos · 6 especies (cartografía base requiere carga previa)",
  },
  {
    zoneId: "soria_pinar_grande",
    name: "Pinar Grande y Navaleno (Soria)",
    shortName: "Pinar Grande",
    estimatedMb: 15.2,
    areaLabel: "Datos +10d y cotos · 6 especies (cartografía base requiere carga previa)",
  },
  {
    zoneId: "soria_urbion",
    name: "Pinares de Urbión (Soria)",
    shortName: "Pinares de Urbión",
    estimatedMb: 14.6,
    areaLabel: "Datos +10d y cotos · 6 especies (cartografía base requiere carga previa)",
  },
  {
    zoneId: "segovia_montes",
    name: "Montes de Segovia y Valsaín",
    shortName: "Montes de Segovia",
    estimatedMb: 13.8,
    areaLabel: "Datos +10d y cotos · 6 especies (cartografía base requiere carga previa)",
  },
  {
    zoneId: "avila_gredos",
    name: "Sierra de Gredos – El Tiemblo (Ávila)",
    shortName: "Gredos – El Tiemblo",
    estimatedMb: 13.4,
    areaLabel: "Datos +10d y cotos · 6 especies (cartografía base requiere carga previa)",
  },
  {
    zoneId: "cantalojas_galve",
    name: "Cantalojas – Galve de Sorbe (Guadalajara)",
    shortName: "Cantalojas – Galve",
    estimatedMb: 13.6,
    areaLabel: "Datos +10d y cotos · 6 especies (cartografía base requiere carga previa)",
  },
  {
    zoneId: "burgos_pinares",
    name: "Pinares de Burgos (Quintanar – Neila)",
    shortName: "Pinares de Burgos",
    estimatedMb: 13.6,
    areaLabel: "Datos +10d y cotos · 6 especies (cartografía base requiere carga previa)",
  },
  {
    zoneId: "rioja_cameros",
    name: "Sierra de Cameros (Cebollera, La Rioja)",
    shortName: "Cameros",
    estimatedMb: 15.8,
    areaLabel: "Datos +10d, cotos y días cerrados · 6 especies (cartografía base requiere carga previa)",
  },
];

export interface OfflinePackMeta {
  zoneId: BaseZoneId;
  downloadedAt: string;
  baseDate: string;
  validUntilDate: string;
  estimatedMb: number;
  storedKb: number;
  speciesCount: number;
  daysCovered: number;
}

export interface OfflinePackData {
  meta: OfflinePackMeta;
  forecasts: Record<string, ForecastResponse>;
  improving: Record<string, ImprovingSectorsResponse>;
  summaries?: Record<string, unknown>;
  cotosGeojson?: unknown;
  zonesGeojson?: unknown;
}

function addDays(iso: string, offset: number): string {
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  const dt = new Date(y, (m || 1) - 1, (d || 1) + offset);
  return `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, "0")}-${String(
    dt.getDate()
  ).padStart(2, "0")}`;
}

function todayIso(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(
    d.getDate()
  ).padStart(2, "0")}`;
}

export async function loadOfflinePackIndex(): Promise<Record<string, OfflinePackMeta>> {
  try {
    const raw = await AsyncStorage.getItem(OFFLINE_INDEX_KEY);
    if (!raw) return {};
    const parsed = JSON.parse(raw);
    return parsed && typeof parsed === "object" ? parsed : {};
  } catch {
    return {};
  }
}

export async function deleteOfflinePack(zoneId: BaseZoneId): Promise<Record<string, OfflinePackMeta>> {
  const index = await loadOfflinePackIndex();
  delete index[zoneId];
  await Promise.all([
    AsyncStorage.setItem(OFFLINE_INDEX_KEY, JSON.stringify(index)),
    AsyncStorage.removeItem(`${OFFLINE_DATA_PREFIX}${zoneId}`),
  ]);
  return index;
}

export async function hasOfflinePack(zoneId: string): Promise<boolean> {
  if (!zoneId) return false;
  const index = await loadOfflinePackIndex();
  return Boolean(index[zoneId]);
}

export async function getCachedOfflineSummary(
  zoneId: string,
  species: SpeciesId
): Promise<SummaryResponse | null> {
  try {
    const raw = await AsyncStorage.getItem(`${OFFLINE_DATA_PREFIX}${zoneId}`);
    if (!raw) return null;
    const pack = JSON.parse(raw) as OfflinePackData;
    const entry = pack?.summaries?.[species];
    return entry ? (entry as SummaryResponse) : null;
  } catch {
    return null;
  }
}

export async function getCachedOfflineForecast(
  zoneId: string,
  species: SpeciesId
): Promise<ForecastResponse | null> {
  try {
    const raw = await AsyncStorage.getItem(`${OFFLINE_DATA_PREFIX}${zoneId}`);
    if (!raw) return null;
    const pack = JSON.parse(raw) as OfflinePackData;
    return pack?.forecasts?.[species] || null;
  } catch {
    return null;
  }
}

export async function getCachedOfflineImproving(
  zoneId: string,
  species: SpeciesId
): Promise<ImprovingSectorsResponse | null> {
  try {
    const raw = await AsyncStorage.getItem(`${OFFLINE_DATA_PREFIX}${zoneId}`);
    if (!raw) return null;
    const pack = JSON.parse(raw) as OfflinePackData;
    return pack?.improving?.[species] || null;
  } catch {
    return null;
  }
}

export async function downloadOfflinePack(params: {
  baseUrl: string;
  zoneId: BaseZoneId;
  authToken?: string | null;
  onProgress?: (pct: number, stage: string) => void;
}): Promise<OfflinePackMeta> {
  const cleanBase = params.baseUrl.replace(/\/+$/, "");
  const spec = OFFLINE_PACK_SPECS.find((s) => s.zoneId === params.zoneId) || OFFLINE_PACK_SPECS[0];
  const anchorDate = todayIso();
  const validUntilDate = addDays(anchorDate, 10);
  const token = params.authToken ?? getAuthToken();

  const fetchJsonSafe = async (path: string) => {
    const headers: Record<string, string> = {};
    if (token) {
      headers.Authorization = `Bearer ${token}`;
    }
    const resp = await fetch(`${cleanBase}${path}`, { headers });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    return resp.json();
  };

  params.onProgress?.(8, "Descargando datos de comarca y cotos...");
  const [zonesGeojson, cotosGeojson] = await Promise.all([
    fetchJsonSafe("/api/zones").catch(() => null),
    fetchJsonSafe(`/api/cotos?date=${encodeURIComponent(anchorDate)}`).catch(() => null),
  ]);

  const forecasts: Record<string, ForecastResponse> = {};
  const improving: Record<string, ImprovingSectorsResponse> = {};
  const summaries: Record<string, unknown> = {};

  for (let i = 0; i < SPECIES_OPTIONS.length; i++) {
    const sp = SPECIES_OPTIONS[i];
    const basePct = 18 + Math.round((i / SPECIES_OPTIONS.length) * 72);
    params.onProgress?.(
      basePct,
      `Descargando predicción +10 días (${sp.shortName})...`
    );

    const qsFc = new URLSearchParams({
      zone: params.zoneId,
      species: sp.id,
      date: anchorDate,
      scenario: "climatology",
      live: "true",
      days: "10",
    });
    const qsImp = new URLSearchParams({
      zone: params.zoneId,
      species: sp.id,
      date: anchorDate,
      scenario: "climatology",
      live: "true",
      top_n: "5",
    });
    const qsSum = new URLSearchParams({
      zone: params.zoneId,
      species: sp.id,
      date: anchorDate,
      scenario: "climatology",
      live: "true",
    });

    const [fc, imp, sum] = await Promise.all([
      fetchJsonSafe(`/api/forecast?${qsFc.toString()}`),
      fetchJsonSafe(`/api/improving_sectors?${qsImp.toString()}`),
      fetchJsonSafe(`/api/summary?${qsSum.toString()}`).catch(() => null),
    ]);

    forecasts[sp.id] = fc as ForecastResponse;
    improving[sp.id] = imp as ImprovingSectorsResponse;
    if (sum) {
      summaries[sp.id] = sum;
    }
  }

  params.onProgress?.(
    94,
    "Guardando datos +10d y cotos sin conexión (cartografía base requiere carga previa)..."
  );

  const draftData: OfflinePackData = {
    meta: {
      zoneId: params.zoneId,
      downloadedAt: new Date().toISOString(),
      baseDate: anchorDate,
      validUntilDate,
      estimatedMb: spec.estimatedMb,
      storedKb: 0,
      speciesCount: SPECIES_OPTIONS.length,
      daysCovered: 10,
    },
    forecasts,
    improving,
    summaries,
    zonesGeojson,
    cotosGeojson,
  };

  const serialized = JSON.stringify(draftData);
  draftData.meta.storedKb = Math.max(1, Math.round(serialized.length / 1024));

  await AsyncStorage.setItem(
    `${OFFLINE_DATA_PREFIX}${params.zoneId}`,
    JSON.stringify(draftData)
  );

  const index = await loadOfflinePackIndex();
  index[params.zoneId] = draftData.meta;
  await AsyncStorage.setItem(OFFLINE_INDEX_KEY, JSON.stringify(index));

  params.onProgress?.(100, "Descarga completada");
  return draftData.meta;
}
