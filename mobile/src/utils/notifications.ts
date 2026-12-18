import AsyncStorage from "@react-native-async-storage/async-storage";
import { Platform } from "react-native";
import { BoletariaApi, CalendarWatchRecord } from "../api/client";

const LOCAL_DEVICE_TOKEN_KEY = "boletaria_mobile_local_push_token_v1";

interface ExpoNotificationsLike {
  getPermissionsAsync?: () => Promise<{ status?: string; granted?: boolean }>;
  requestPermissionsAsync?: () => Promise<{ status?: string; granted?: boolean }>;
  getExpoPushTokenAsync?: (opts?: { projectId?: string }) => Promise<{ data?: string }>;
  setNotificationChannelAsync?: (
    channelId: string,
    channel: Record<string, unknown>
  ) => Promise<unknown>;
}

export interface NotificationSyncResult {
  status: "granted" | "denied" | "fallback" | "error";
  pushToken: string | null;
  synced: boolean;
  message: string;
}

/**
 * Safely probes `expo-notifications` at runtime without breaking Metro bundling
 * or Expo Go when the optional native package is not installed yet.
 */
function probeExpoNotifications(): ExpoNotificationsLike | null {
  try {
    const g = globalThis as Record<string, unknown>;
    const dynRequire = g.require as ((id: string) => unknown) | undefined;
    if (typeof dynRequire === "function") {
      const modName = ["expo", "notifications"].join("-");
      const mod = dynRequire(modName) as ExpoNotificationsLike | undefined;
      if (mod && typeof mod.getPermissionsAsync === "function") {
        return mod;
      }
    }
  } catch {
    // Package is not installed or unavailable in Expo Go; fall back cleanly.
  }
  return null;
}

async function getOrCreateLocalDeviceToken(): Promise<string> {
  try {
    const existing = await AsyncStorage.getItem(LOCAL_DEVICE_TOKEN_KEY);
    if (existing) return existing;
    const rand = Math.random().toString(36).slice(2, 10) + Date.now().toString(36);
    const token = `boletaria-device-${Platform.OS}-${rand}`;
    await AsyncStorage.setItem(LOCAL_DEVICE_TOKEN_KEY, token);
    return token;
  } catch {
    return `boletaria-device-${Platform.OS}-ephemeral`;
  }
}

export async function registerDeviceNotifications(
  api: BoletariaApi,
  prefs?: Record<string, unknown>,
  options?: { requestPermission?: boolean }
): Promise<NotificationSyncResult> {
  const notifications = probeExpoNotifications();
  const shouldRequest = options?.requestPermission !== false;

  let pushToken: string | null = null;
  let permissionState: "granted" | "denied" | "fallback" = "fallback";

  if (notifications) {
    try {
      let current = await notifications.getPermissionsAsync?.();
      let granted = Boolean(current?.granted || current?.status === "granted");
      if (!granted && shouldRequest) {
        current = await notifications.requestPermissionsAsync?.();
        granted = Boolean(current?.granted || current?.status === "granted");
      }

      if (granted) {
        permissionState = "granted";
        if (Platform.OS === "android" && notifications.setNotificationChannelAsync) {
          await notifications
            .setNotificationChannelAsync("boletaria-alerts", {
              name: "Alertas Boletaria",
              importance: 4,
            })
            .catch(() => {});
        }
        const projectId =
          typeof process !== "undefined" && process.env?.EXPO_PUBLIC_EAS_PROJECT_ID
            ? String(process.env.EXPO_PUBLIC_EAS_PROJECT_ID).trim()
            : undefined;
        const tokenRes = await notifications
          .getExpoPushTokenAsync?.(projectId ? { projectId } : undefined)
          .catch(() => null);
        if (tokenRes && typeof tokenRes.data === "string" && tokenRes.data.trim()) {
          pushToken = tokenRes.data.trim();
        }
      } else {
        permissionState = "denied";
      }
    } catch {
      permissionState = "fallback";
    }
  }

  const effectiveToken = pushToken || (await getOrCreateLocalDeviceToken());

  try {
    await api.registerPushToken({
      token: effectiveToken,
      platform: Platform.OS,
      prefs: prefs || {},
    });

    if (permissionState === "granted" && pushToken) {
      return {
        status: "granted",
        pushToken,
        synced: true,
        message: "Push nativo activo y sincronizado con Boletaria.",
      };
    }
    if (permissionState === "denied") {
      return {
        status: "denied",
        pushToken: null,
        synced: true,
        message: "Permiso push denegado en el sistema; preferencias guardadas en el servidor.",
      };
    }
    return {
      status: "fallback",
      pushToken: effectiveToken,
      synced: true,
      message: "Preferencias sincronizadas (push nativo disponible en EAS Build).",
    };
  } catch {
    return {
      status: permissionState === "denied" ? "denied" : "error",
      pushToken,
      synced: false,
      message: "Preferencias guardadas en este dispositivo (sin conexión al servidor).",
    };
  }
}

export async function syncNotificationPreferences(
  apiBaseUrl: string,
  prefs: Record<string, unknown>,
  options?: { requestPermission?: boolean }
): Promise<NotificationSyncResult> {
  const api = new BoletariaApi(apiBaseUrl);
  return registerDeviceNotifications(api, prefs, options);
}

export async function syncCalendarWatchToggle(params: {
  apiBaseUrl: string;
  date: string;
  zoneId: string;
  species: string;
  label?: string;
  enabled: boolean;
}): Promise<boolean> {
  try {
    const api = new BoletariaApi(params.apiBaseUrl);
    if (params.enabled) {
      await api.saveCalendarWatch({
        date: params.date,
        zone_id: params.zoneId,
        species: params.species,
        label: params.label,
      });
    } else {
      await api.deleteCalendarWatch(params.date);
    }
    return true;
  } catch {
    // Non-blocking when offline or against older local backend
    return false;
  }
}

export async function fetchRemoteCalendarWatches(
  apiBaseUrl: string
): Promise<CalendarWatchRecord[]> {
  try {
    const api = new BoletariaApi(apiBaseUrl);
    return await api.listCalendarWatches();
  } catch {
    return [];
  }
}
