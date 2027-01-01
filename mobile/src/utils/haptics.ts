import AsyncStorage from "@react-native-async-storage/async-storage";
import * as ExpoHaptics from "expo-haptics";
import { PREFS_STORAGE_KEY } from "../permits/notices";

export { ImpactFeedbackStyle, NotificationFeedbackType } from "expo-haptics";

let hapticsEnabledCache = true;
let loaded = false;

export async function initHapticsPreference(): Promise<boolean> {
  try {
    const raw = await AsyncStorage.getItem(PREFS_STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as { hapticsEnabled?: unknown };
      if (typeof parsed?.hapticsEnabled === "boolean") {
        hapticsEnabledCache = parsed.hapticsEnabled;
      }
    }
  } catch {
    // Keep default (true)
  } finally {
    loaded = true;
  }
  return hapticsEnabledCache;
}

export function setHapticsEnabled(enabled: boolean): void {
  hapticsEnabledCache = Boolean(enabled);
  loaded = true;
}

function ensureLoaded(): void {
  if (!loaded) {
    void initHapticsPreference();
  }
}

export async function selectionAsync(): Promise<void> {
  ensureLoaded();
  if (!hapticsEnabledCache) return;
  await ExpoHaptics.selectionAsync();
}

export async function impactAsync(
  style: ExpoHaptics.ImpactFeedbackStyle = ExpoHaptics.ImpactFeedbackStyle.Light
): Promise<void> {
  ensureLoaded();
  if (!hapticsEnabledCache) return;
  await ExpoHaptics.impactAsync(style);
}

export async function notificationAsync(
  type: ExpoHaptics.NotificationFeedbackType = ExpoHaptics.NotificationFeedbackType.Success
): Promise<void> {
  ensureLoaded();
  if (!hapticsEnabledCache) return;
  await ExpoHaptics.notificationAsync(type);
}
