import AsyncStorage from "@react-native-async-storage/async-storage";
import * as SecureStore from "expo-secure-store";
import { forgetHolder } from "../permits/holder";
import { forgetPapers } from "../permits/papers";
import { NativeModules } from "react-native";
import {
  AccountPayload,
  CustomZone,
  FindingRecord,
  ForecastResponse,
  ImprovingSectorsResponse,
  InspectResponse,
  SpeciesId,
} from "../types";
import {
  getCachedOfflineForecast,
  getCachedOfflineImproving,
} from "../utils/offlinePacks";

const SERVER_URL_KEY = "boletaria_mobile_server_url_v1";
const CACHE_ACCOUNT_KEY = "boletaria_mobile_cache_account_v1";
const CACHE_FINDINGS_KEY = "boletaria_mobile_cache_findings_v1";
const AUTH_SESSION_KEY = "boletaria_mobile_auth_session_v1";
const AUTH_TOKEN_SECURE_KEY = "boletaria_mobile_auth_token_v1";
const PHONE_OWNER_KEY = "boletaria_mobile_phone_owner_v1";
const SECURE_STORE_OPTS: SecureStore.SecureStoreOptions = {
  keychainAccessible: SecureStore.WHEN_UNLOCKED_THIS_DEVICE_ONLY,
};

export interface StoredAuthSession {
  email: string;
  name: string;
  provider: "google" | "email";
  signedInAt: string;
  accessToken?: string;
  userId?: string;
}

export interface AuthAccountResponse extends AccountPayload {
  access_token?: string;
  user_id?: string;
}

export interface CalendarWatchRecord {
  id?: number | string;
  watch_date?: string;
  date?: string;
  zone_id: string;
  species: string;
  label?: string;
  created_at?: string;
}

export const SERVICE_UNAVAILABLE_MSG =
  "Servicio de cuentas temporalmente no disponible. Inténtalo de nuevo en unos minutos.";

export class ApiHttpError extends Error {
  status: number;
  code?: string;
  constructor(message: string, status: number, code?: string) {
    super(message);
    this.name = "ApiHttpError";
    this.status = status;
    this.code = code;
  }
}

export function isServiceUnavailableError(err: unknown): boolean {
  if (err instanceof ApiHttpError) return err.status === 503;
  if (err && typeof err === "object" && "status" in err) {
    return (err as { status?: unknown }).status === 503;
  }
  return false;
}

let currentAuthToken: string | null = null;

export function getAuthToken(): string | null {
  return currentAuthToken;
}

export function setAuthToken(token: string | null | undefined): void {
  const clean = typeof token === "string" ? token.trim() : "";
  currentAuthToken = clean ? clean : null;
}

async function readSecureAuthToken(): Promise<string | null> {
  try {
    const token = await SecureStore.getItemAsync(AUTH_TOKEN_SECURE_KEY, SECURE_STORE_OPTS);
    return token && token.trim() ? token.trim() : null;
  } catch {
    return null;
  }
}

async function writeSecureAuthToken(token: string | null | undefined): Promise<void> {
  const clean = typeof token === "string" ? token.trim() : "";
  try {
    if (clean) {
      await SecureStore.setItemAsync(AUTH_TOKEN_SECURE_KEY, clean, SECURE_STORE_OPTS);
    } else {
      await SecureStore.deleteItemAsync(AUTH_TOKEN_SECURE_KEY, SECURE_STORE_OPTS);
    }
  } catch {
    // Best-effort when SecureStore is unavailable (e.g. web)
  }
}

async function deleteSecureAuthToken(): Promise<void> {
  try {
    await SecureStore.deleteItemAsync(AUTH_TOKEN_SECURE_KEY, SECURE_STORE_OPTS);
  } catch {
    // Best-effort cleanup
  }
}

export async function loadAuthSession(): Promise<StoredAuthSession | null> {
  try {
    const raw = await AsyncStorage.getItem(AUTH_SESSION_KEY);
    if (!raw) {
      setAuthToken(null);
      return null;
    }
    const parsed = JSON.parse(raw) as StoredAuthSession;
    if (parsed && typeof parsed.email === "string" && parsed.email.includes("@")) {
      let secureToken = await readSecureAuthToken();
      // Transparent one-time migration of legacy JWT stored in AsyncStorage to SecureStore
      if (typeof parsed.accessToken === "string" && parsed.accessToken.trim()) {
        const legacyToken = parsed.accessToken.trim();
        if (!secureToken) {
          await writeSecureAuthToken(legacyToken);
          secureToken = legacyToken;
        }
        const { accessToken: _legacy, ...metadataOnly } = parsed;
        await AsyncStorage.setItem(AUTH_SESSION_KEY, JSON.stringify(metadataOnly)).catch(() => {});
      }
      setAuthToken(secureToken);
      return {
        ...parsed,
        accessToken: secureToken || undefined,
      };
    }
    setAuthToken(null);
    return null;
  } catch {
    setAuthToken(null);
    return null;
  }
}

/** El servidor da un token nuevo de vez en cuando a quien usa la app, para que la sesión no caduque a mitad de temporada */
export async function keepRenewedToken(fresh: string | null, used: string | null): Promise<void> {
  const token = (fresh || "").trim();
  if (!token || !used || currentAuthToken !== used) return; // mientras tanto ha salido o ha entrado otra persona
  setAuthToken(token);
  await writeSecureAuthToken(token);
}

export async function saveAuthSession(session: StoredAuthSession): Promise<void> {
  const email = session.email.trim().toLowerCase();
  const owner = await AsyncStorage.getItem(PHONE_OWNER_KEY).catch(() => null);
  if (owner && owner !== email) await forgetPrivateThings();
  await AsyncStorage.setItem(PHONE_OWNER_KEY, email);
  const token = typeof session.accessToken === "string" ? session.accessToken.trim() : "";
  setAuthToken(token || null);
  await writeSecureAuthToken(token || null);
  const { accessToken: _omit, ...metadataOnly } = session;
  await AsyncStorage.setItem(AUTH_SESSION_KEY, JSON.stringify(metadataOnly));
}

export async function clearStaleAuthToken(): Promise<void> {
  setAuthToken(null);
  await deleteSecureAuthToken();
  try {
    const raw = await AsyncStorage.getItem(AUTH_SESSION_KEY);
    if (!raw) return;
    const parsed = JSON.parse(raw) as StoredAuthSession;
    if (parsed && parsed.accessToken) {
      const next: StoredAuthSession = { ...parsed };
      delete next.accessToken;
      await AsyncStorage.setItem(AUTH_SESSION_KEY, JSON.stringify(next));
    }
  } catch {
    // Best-effort cleanup
  }
}

/** Lo que solo está en el teléfono y es de una persona */
async function forgetPrivateThings(): Promise<void> {
  await forgetHolder().catch(() => {}); // el DNI y el nombre de los permisos
  await forgetPapers(); // las copias de los PDF
  await AsyncStorage.multiRemove([
    "boletaria_watched_calendar_days_v1",
    "boletaria_recolector_sessions_v1",
    "boletaria_recolector_thread_v1",
    "boletaria_recolector_active_session_v1",
  ]);
}

/** Al cerrar sesión o borrar la cuenta: no queda nada suyo */
export async function clearAuthSession(): Promise<void> {
  setAuthToken(null);
  await deleteSecureAuthToken();
  await forgetPrivateThings();
  await AsyncStorage.multiRemove([AUTH_SESSION_KEY, CACHE_ACCOUNT_KEY, CACHE_FINDINGS_KEY, PHONE_OWNER_KEY]);
}

/**
 * La sesión ha caducado, pero el teléfono es de la misma persona: se le pide que entre y nada más.
 * Su permiso, su nombre y sus avisos la esperan. Si entra otra, `saveAuthSession` lo borra todo antes.
 */
export async function expireAuthSession(): Promise<void> {
  const raw = await AsyncStorage.getItem(AUTH_SESSION_KEY).catch(() => null);
  let email = "";
  try {
    email = String(JSON.parse(raw || "{}").email || "").trim().toLowerCase();
  } catch {
    // una sesión ilegible es como no saber de quién es
  }
  const owner = email || (await AsyncStorage.getItem(PHONE_OWNER_KEY).catch(() => null));
  if (!owner) return clearAuthSession();
  await AsyncStorage.setItem(PHONE_OWNER_KEY, owner);
  setAuthToken(null);
  await deleteSecureAuthToken();
  await AsyncStorage.multiRemove([AUTH_SESSION_KEY, CACHE_ACCOUNT_KEY, CACHE_FINDINGS_KEY]);
}

const ENV_API_URL =
  typeof process !== "undefined" && process.env && process.env.EXPO_PUBLIC_API_URL
    ? String(process.env.EXPO_PUBLIC_API_URL).trim().replace(/\/+$/, "")
    : "";

const LEGACY_DEFAULT_SERVER_URL = "http://192.168.1.100:8050";

function resolveDevServerUrlFromMetro(): string {
  try {
    const scriptURL = (NativeModules as any)?.SourceCode?.scriptURL;
    if (typeof scriptURL !== "string" || !scriptURL) return "";
    const m = /^https?:\/\/([^/:?#]+)(?::\d+)?\//i.exec(scriptURL.trim());
    if (!m) return "";
    const host = m[1].trim();
    if (!host || /\.(exp\.direct|ngrok\.io|ngrok-free\.app|expo\.dev)$/i.test(host)) {
      return "";
    }
    return `http://${host}:8050`;
  } catch {
    return "";
  }
}

function isPrivateLanApiUrl(url: string): boolean {
  return /^http:\/\/(192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+|172\.(1[6-9]|2\d|3[01])\.\d+\.\d+|127\.0\.0\.1|localhost)(:\d+)?$/i.test(
    url.trim()
  );
}

async function probeHealthFast(baseUrl: string, timeoutMs = 1800): Promise<boolean> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const resp = await fetch(`${baseUrl.replace(/\/+$/, "")}/api/health`, {
      method: "GET",
      signal: controller.signal,
    });
    return resp.ok;
  } catch {
    return false;
  } finally {
    clearTimeout(timer);
  }
}

export const METRO_DEV_SERVER_URL = resolveDevServerUrlFromMetro();

// Uses EXPO_PUBLIC_API_URL in EAS builds; auto-detects Metro LAN host in dev; falls back to LAN default
export const DEFAULT_SERVER_URL =
  ENV_API_URL || METRO_DEV_SERVER_URL || LEGACY_DEFAULT_SERVER_URL;

export function normalizeBaseUrl(raw: string): string {
  const trimmed = (raw || "").trim().replace(/\/+$/, "");
  if (!trimmed) return DEFAULT_SERVER_URL;
  if (!/^https?:\/\//i.test(trimmed)) {
    return `http://${trimmed}`;
  }
  return trimmed;
}

export async function loadSavedServerUrl(): Promise<string> {
  try {
    const savedRaw = await AsyncStorage.getItem(SERVER_URL_KEY);
    if (!savedRaw) return DEFAULT_SERVER_URL;
    const saved = normalizeBaseUrl(savedRaw);
    // If saved URL is an old unreachable LAN IP (e.g. DHCP changed or legacy .100 default),
    // automatically heal to the active Metro host IP when it answers /api/health.
    if (
      !ENV_API_URL &&
      METRO_DEV_SERVER_URL &&
      saved !== METRO_DEV_SERVER_URL &&
      isPrivateLanApiUrl(saved)
    ) {
      const savedOk = await probeHealthFast(saved, 1500);
      if (!savedOk) {
        const metroOk = await probeHealthFast(METRO_DEV_SERVER_URL, 2000);
        if (metroOk) {
          await AsyncStorage.setItem(SERVER_URL_KEY, METRO_DEV_SERVER_URL).catch(() => {});
          return METRO_DEV_SERVER_URL;
        }
      }
    }
    return saved;
  } catch {
    return DEFAULT_SERVER_URL;
  }
}

export async function saveServerUrl(url: string): Promise<string> {
  const clean = normalizeBaseUrl(url);
  await AsyncStorage.setItem(SERVER_URL_KEY, clean);
  return clean;
}

export function getTodayIso(): string {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

export function daysFromToday(isoDate: string): number {
  if (!isoDate || !/^\d{4}-\d{2}-\d{2}$/.test(isoDate)) return 0;
  const today = getTodayIso();
  return Math.round(
    (new Date(`${isoDate}T12:00:00Z`).getTime() - new Date(`${today}T12:00:00Z`).getTime()) /
      86400000
  );
}

export function addDaysIso(isoDate: string, delta: number): string {
  const d = new Date(`${isoDate}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() + delta);
  return d.toISOString().slice(0, 10);
}

export function isLiveTenDayWindow(dateIso: string, live: boolean): boolean {
  if (!live) return false;
  const diff = daysFromToday(dateIso);
  return diff >= 0 && diff <= 10;
}

export function haversineKm(lon1: number, lat1: number, lon2: number, lat2: number): number {
  const toRad = (v: number) => (v * Math.PI) / 180;
  const dLat = toRad(lat2 - lat1);
  const dLon = toRad(lon2 - lon1);
  const a =
    Math.sin(dLat / 2) * Math.sin(dLat / 2) +
    Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLon / 2) * Math.sin(dLon / 2);
  return 6371.0 * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

async function fetchJson<T>(
  baseUrl: string,
  path: string,
  init?: RequestInit,
  timeoutMs = 25000,
  allowAuthRetry = true
): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  const cleanBase = normalizeBaseUrl(baseUrl);
  const sentToken = currentAuthToken;
  const isReadGet = !init?.method || init.method.toUpperCase() === "GET";
  try {
    const authHeaders: Record<string, string> = sentToken
      ? { Authorization: `Bearer ${sentToken}` }
      : {};
    const bodyHeaders: Record<string, string> =
      init?.body != null ? { "Content-Type": "application/json" } : {};
    const resp = await fetch(`${cleanBase}${path}`, {
      ...init,
      signal: controller.signal,
      headers: {
        ...bodyHeaders,
        ...authHeaders,
        ...(init?.headers || {}),
      },
    });
    if (resp.status === 401 && sentToken && isReadGet && allowAuthRetry) {
      await clearStaleAuthToken();
      return fetchJson<T>(baseUrl, path, init, timeoutMs, false);
    }
    await keepRenewedToken(resp.headers.get("X-Boletaria-Token"), sentToken);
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
      throw new Error("El servidor tardó demasiado en responder. Pulsa Reintentar.");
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

interface RawAuthTokenPayload {
  access_token?: string;
  token_type?: string;
  user_id?: string;
  account?: AccountPayload;
  user?: AccountPayload["user"];
}

function unwrapAuthPayload(raw: RawAuthTokenPayload): AuthAccountResponse {
  if (raw.access_token) {
    setAuthToken(raw.access_token);
  }
  const account: AccountPayload = raw.account
    ? raw.account
    : (raw as unknown as AccountPayload);
  AsyncStorage.setItem(CACHE_ACCOUNT_KEY, JSON.stringify(account)).catch(() => {});
  return {
    ...account,
    access_token: raw.access_token || currentAuthToken || undefined,
    user_id: raw.user_id,
  };
}

export class BoletariaApi {
  baseUrl: string;

  constructor(baseUrl: string) {
    this.baseUrl = normalizeBaseUrl(baseUrl);
  }

  async checkHealth(): Promise<{ status: string; pilot?: string }> {
    return fetchJson(this.baseUrl, "/api/health", undefined, 5000);
  }

  async checkInviteRequired(): Promise<{ invite_only: boolean; google_login: boolean }> {
    try {
      const res = await fetchJson<{ invite_only?: boolean; google_dev_login?: boolean }>(
        this.baseUrl,
        "/api/auth/invite",
        undefined,
        5000
      );
      // Not connected to Google yet: only test servers accept it
      return { invite_only: Boolean(res?.invite_only), google_login: res?.google_dev_login === true };
    } catch {
      return { invite_only: false, google_login: false };
    }
  }

  async getAccount(): Promise<AccountPayload> {
    const data = await fetchJson<AccountPayload>(
      this.baseUrl,
      "/api/account",
      undefined,
      25000,
      false
    );
    AsyncStorage.setItem(CACHE_ACCOUNT_KEY, JSON.stringify(data)).catch(() => {});
    return data;
  }

  async getCachedAccount(): Promise<AccountPayload | null> {
    try {
      const raw = await AsyncStorage.getItem(CACHE_ACCOUNT_KEY);
      return raw ? (JSON.parse(raw) as AccountPayload) : null;
    } catch {
      return null;
    }
  }

  async demoLogin(): Promise<AuthAccountResponse> {
    return this.loginWithGoogle({
      adult: true,
      email: "explorador.beta@gmail.com",
      name: "Explorador Beta",
    });
  }

  async loginWithEmail(params: {
    email: string;
    password?: string;
    name?: string;
  }): Promise<AuthAccountResponse> {
    const cleanEmail = params.email.trim().toLowerCase();
    const fallbackName =
      (params.name || "").trim() ||
      cleanEmail
        .split("@")[0]
        .replace(/[._-]+/g, " ")
        .replace(/\b\w/g, (ch) => ch.toUpperCase());

    if (params.password && params.password.trim().length > 0) {
      try {
        const raw = await fetchJson<RawAuthTokenPayload>(this.baseUrl, "/api/auth/login", {
          method: "POST",
          body: JSON.stringify({
            email: cleanEmail,
            password: params.password,
            name: fallbackName,
          }),
        });
        return unwrapAuthPayload(raw);
      } catch (err) {
        if (!(err instanceof ApiHttpError && err.status === 404)) {
          throw err;
        }
      }
    }

    const data = await fetchJson<AccountPayload>(this.baseUrl, "/api/account/login", {
      method: "POST",
      body: JSON.stringify({
        email: cleanEmail,
        name: fallbackName,
      }),
    });
    AsyncStorage.setItem(CACHE_ACCOUNT_KEY, JSON.stringify(data)).catch(() => {});
    return data;
  }

  async registerWithEmail(params: {
    name: string;
    email: string;
    password?: string;
    inviteCode?: string;
    adult?: boolean;
  }): Promise<AuthAccountResponse> {
    const cleanEmail = params.email.trim().toLowerCase();
    const cleanName = params.name.trim() || cleanEmail.split("@")[0];
    const cleanInvite = (params.inviteCode || "").trim();

    try {
      const body: Record<string, string | boolean> = {
        adult: params.adult === true,
        name: cleanName,
        email: cleanEmail,
        password: params.password || "",
      };
      if (cleanInvite) {
        body.invite_code = cleanInvite;
      }
      const raw = await fetchJson<RawAuthTokenPayload>(this.baseUrl, "/api/auth/register", {
        method: "POST",
        body: JSON.stringify(body),
      });
      return unwrapAuthPayload(raw);
    } catch (err) {
      if (!(err instanceof ApiHttpError && err.status === 404)) {
        throw err;
      }
    }

    try {
      const data = await fetchJson<AccountPayload>(this.baseUrl, "/api/account/register", {
        method: "POST",
        body: JSON.stringify({
          name: cleanName,
          email: cleanEmail,
        }),
      });
      AsyncStorage.setItem(CACHE_ACCOUNT_KEY, JSON.stringify(data)).catch(() => {});
      return data;
    } catch (err) {
      if (!(err instanceof ApiHttpError && err.status === 404)) {
        throw err;
      }
      const data = await fetchJson<AccountPayload>(this.baseUrl, "/api/account/login", {
        method: "POST",
        body: JSON.stringify({
          name: cleanName,
          email: cleanEmail,
        }),
      });
      AsyncStorage.setItem(CACHE_ACCOUNT_KEY, JSON.stringify(data)).catch(() => {});
      return data;
    }
  }

  async loginWithGoogle(params: {
    idToken?: string;
    email: string;
    name?: string;
    inviteCode?: string;
    adult?: boolean;
  }): Promise<AuthAccountResponse> {
    const cleanEmail = params.email.trim().toLowerCase();
    const fallbackName =
      (params.name || "").trim() ||
      cleanEmail
        .split("@")[0]
        .replace(/[._-]+/g, " ")
        .replace(/\b\w/g, (ch) => ch.toUpperCase());

    try {
      const body: Record<string, string | boolean> = {
        email: cleanEmail,
        name: fallbackName,
      };
      if (params.adult) {
        body.adult = true;
      }
      if (params.idToken) {
        body.id_token = params.idToken;
      }
      if (params.inviteCode && params.inviteCode.trim()) {
        body.invite_code = params.inviteCode.trim();
      }
      const raw = await fetchJson<RawAuthTokenPayload>(this.baseUrl, "/api/auth/google", {
        method: "POST",
        body: JSON.stringify(body),
      });
      return unwrapAuthPayload(raw);
    } catch (err) {
      if (!(err instanceof ApiHttpError && err.status === 404)) {
        throw err;
      }
    }

    const data = await fetchJson<AccountPayload>(this.baseUrl, "/api/account/login", {
      method: "POST",
      body: JSON.stringify({
        email: cleanEmail,
        name: fallbackName,
      }),
    });
    AsyncStorage.setItem(CACHE_ACCOUNT_KEY, JSON.stringify(data)).catch(() => {});
    return data;
  }

  async deleteAccount(): Promise<{ deleted: boolean; user_id?: string }> {
    const res = await fetchJson<{ deleted: boolean; user_id?: string }>(
      this.baseUrl,
      "/api/auth/account",
      { method: "DELETE" },
      10000
    );
    await clearAuthSession();
    return res;
  }

  async registerPushToken(params: {
    token: string;
    platform: string;
    prefs?: Record<string, unknown>;
  }): Promise<{ registered: boolean }> {
    return fetchJson<{ registered: boolean }>(
      this.baseUrl,
      "/api/notifications/register",
      {
        method: "POST",
        body: JSON.stringify({
          token: params.token,
          platform: params.platform,
          prefs: params.prefs || {},
        }),
      },
      10000
    );
  }

  async saveCalendarWatch(params: {
    date: string;
    zone_id: string;
    species: string;
    label?: string;
  }): Promise<{ watch?: CalendarWatchRecord; watches?: CalendarWatchRecord[] }> {
    return fetchJson<{ watch?: CalendarWatchRecord; watches?: CalendarWatchRecord[] }>(
      this.baseUrl,
      "/api/notifications/watches",
      {
        method: "POST",
        body: JSON.stringify(params),
      },
      10000
    );
  }

  async deleteCalendarWatch(
    dateIso: string,
    opts?: { zone_id?: string; species?: string }
  ): Promise<{ deleted: boolean; watches?: CalendarWatchRecord[] }> {
    const qs = new URLSearchParams();
    if (opts?.zone_id) qs.set("zone_id", opts.zone_id);
    if (opts?.species) qs.set("species", opts.species);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return fetchJson<{ deleted: boolean; watches?: CalendarWatchRecord[] }>(
      this.baseUrl,
      `/api/notifications/watches/${encodeURIComponent(dateIso)}${suffix}`,
      { method: "DELETE" },
      10000
    );
  }

  async logout(): Promise<void> {
    try {
      await fetchJson(this.baseUrl, "/api/account/logout", { method: "POST" }, 5000);
    } catch {
      // Allow signing out cleanly even if LAN server is unreachable
    }
    await clearAuthSession();
  }

  async setFavoriteZone(zoneId: string): Promise<AccountPayload> {
    const data = await fetchJson<AccountPayload>(this.baseUrl, "/api/account/profile", {
      method: "POST",
      body: JSON.stringify({ favorite_zone: zoneId }),
    });
    AsyncStorage.setItem(CACHE_ACCOUNT_KEY, JSON.stringify(data)).catch(() => {});
    return data;
  }

  async updateProfile(patch: {
    name?: string;
    avatar_id?: string;
    plan?: string;
    favorite_zone?: string;
    favorite_species?: SpeciesId;
  }): Promise<AccountPayload> {
    const data = await fetchJson<AccountPayload>(this.baseUrl, "/api/account/profile", {
      method: "POST",
      body: JSON.stringify(patch),
    });
    AsyncStorage.setItem(CACHE_ACCOUNT_KEY, JSON.stringify(data)).catch(() => {});
    return data;
  }

  async createCustomZone(params: {
    name: string;
    center_lon: number;
    center_lat: number;
    radius_km: number;
    set_favorite: boolean;
    shape?: "circle" | "polygon";
    polygon?: Array<[number, number]>;
  }): Promise<AccountPayload & { custom_zone: CustomZone }> {
    const data = await fetchJson<AccountPayload & { custom_zone: CustomZone }>(
      this.baseUrl,
      "/api/account/custom-zones",
      {
        method: "POST",
        body: JSON.stringify(params),
      }
    );
    AsyncStorage.setItem(CACHE_ACCOUNT_KEY, JSON.stringify(data)).catch(() => {});
    return data;
  }

  async deleteCustomZone(zoneId: string): Promise<AccountPayload> {
    const data = await fetchJson<AccountPayload>(
      this.baseUrl,
      `/api/account/custom-zones/${encodeURIComponent(zoneId)}`,
      { method: "DELETE" }
    );
    AsyncStorage.setItem(CACHE_ACCOUNT_KEY, JSON.stringify(data)).catch(() => {});
    return data;
  }

  async listFindings(): Promise<FindingRecord[]> {
    const res = await fetchJson<{ items: FindingRecord[] }>(this.baseUrl, "/api/findings");
    const items = res.items || [];
    AsyncStorage.setItem(CACHE_FINDINGS_KEY, JSON.stringify(items)).catch(() => {});
    return items;
  }

  async getCachedFindings(): Promise<FindingRecord[]> {
    try {
      const raw = await AsyncStorage.getItem(CACHE_FINDINGS_KEY);
      return raw ? (JSON.parse(raw) as FindingRecord[]) : [];
    } catch {
      return [];
    }
  }

  async addFinding(params: {
    lon: number;
    lat: number;
    species: SpeciesId;
    date: string;
    found?: boolean;
    notes?: string;
  }): Promise<FindingRecord> {
    return fetchJson<FindingRecord>(this.baseUrl, "/api/findings", {
      method: "POST",
      body: JSON.stringify({
        lon: params.lon,
        lat: params.lat,
        species: params.species,
        date: params.date,
        found: params.found ?? true,
        notes: params.notes || "Setal privado (app móvil)",
      }),
    });
  }

  async updateFindingSpecies(
    finding: FindingRecord,
    nextSpecies: SpeciesId
  ): Promise<FindingRecord> {
    try {
      return await fetchJson<FindingRecord>(
        this.baseUrl,
        `/api/findings/${encodeURIComponent(String(finding.id))}`,
        {
          method: "PATCH",
          body: JSON.stringify({ species: nextSpecies }),
        }
      );
    } catch (err) {
      if (!(err instanceof ApiHttpError && (err.status === 404 || err.status === 405))) {
        throw err;
      }
      // Seamless fallback only when older local Flask server does not expose PATCH yet
      const recreated = await this.addFinding({
        lon: finding.lon,
        lat: finding.lat,
        species: nextSpecies,
        date: finding.date || getTodayIso(),
        found: finding.found ?? true,
        notes: finding.notes || "Setal privado (app móvil)",
      });
      await this.deleteFinding(finding.id).catch(() => {});
      return recreated;
    }
  }

  async deleteFinding(id: string): Promise<void> {
    await fetchJson(this.baseUrl, `/api/findings/${encodeURIComponent(id)}`, {
      method: "DELETE",
    });
  }

  async inspectPoint(params: {
    lon: number;
    lat: number;
    zone: string;
    species: SpeciesId;
    date: string;
    scenario: string;
    live: boolean;
    hour?: number;
  }): Promise<InspectResponse> {
    const qs = new URLSearchParams({
      lon: params.lon.toFixed(5),
      lat: params.lat.toFixed(5),
      zone: params.zone,
      species: params.species,
      date: params.date,
      scenario: params.scenario,
      live: params.live ? "true" : "false",
    });
    if (params.hour !== undefined && Number.isFinite(params.hour)) {
      qs.set("hour", String(params.hour));
    }
    return fetchJson<InspectResponse>(this.baseUrl, `/api/inspect?${qs.toString()}`);
  }

  async getForecast(params: {
    zone: string;
    species: SpeciesId;
    date: string;
    scenario: string;
    live: boolean;
    lon?: number | null;
    lat?: number | null;
    days?: number;
  }): Promise<ForecastResponse> {
    const qs = new URLSearchParams({
      zone: params.zone,
      species: params.species,
      date: params.date,
      scenario: params.scenario,
      live: params.live ? "true" : "false",
      days: String(params.days ?? 10),
    });
    if (params.lon != null && params.lat != null) {
      qs.set("lon", params.lon.toFixed(5));
      qs.set("lat", params.lat.toFixed(5));
    }
    try {
      return await fetchJson<ForecastResponse>(this.baseUrl, `/api/forecast?${qs.toString()}`);
    } catch (err) {
      const cached = await getCachedOfflineForecast(params.zone, params.species);
      if (cached) return cached;
      throw err;
    }
  }

  async getImprovingSectors(params: {
    zone: string;
    species: SpeciesId;
    date: string;
    scenario: string;
    live: boolean;
    topN?: number;
  }): Promise<ImprovingSectorsResponse> {
    const qs = new URLSearchParams({
      zone: params.zone,
      species: params.species,
      date: params.date,
      scenario: params.scenario,
      live: params.live ? "true" : "false",
      days: "10",
      top_n: String(params.topN ?? 5),
    });
    try {
      return await fetchJson<ImprovingSectorsResponse>(
        this.baseUrl,
        `/api/improving_sectors?${qs.toString()}`
      );
    } catch (err) {
      const cached = await getCachedOfflineImproving(params.zone, params.species);
      if (cached) return cached;
      throw err;
    }
  }
}
