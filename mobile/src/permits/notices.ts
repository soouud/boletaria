import AsyncStorage from "@react-native-async-storage/async-storage";
import { Platform } from "react-native";
import type { PermitRecord } from "../types";
import { permitReminders } from "./reminders";

/**
 * Los avisos de los permisos los guarda y los enseña el propio teléfono: no pasan por ningún servidor y salen sin cobertura.
 * Se rehacen enteros cada vez que cambia la cartera.
 */
export const PREFS_STORAGE_KEY = "boletaria_mobile_device_prefs_v1";
const CHANNEL = "permisos";
const MINE = "permiso-";

type Notifications = typeof import("expo-notifications");

let wallet: PermitRecord[] = [];
let queue: Promise<unknown> = Promise.resolve();
let handlerReady = false;

function notifications(): Notifications | null {
  if (Platform.OS === "web") return null;
  try {
    const mod = require("expo-notifications") as Notifications;
    if (!handlerReady) {
      handlerReady = true;
      mod.setNotificationHandler({
        handleNotification: async () => ({ shouldShowBanner: true, shouldShowList: true, shouldPlaySound: false, shouldSetBadge: false }),
      });
    }
    return mod;
  } catch {
    return null; // una versión de la app montada sin esta pieza
  }
}

async function wanted(): Promise<boolean> {
  try {
    return JSON.parse((await AsyncStorage.getItem(PREFS_STORAGE_KEY)) || "{}").notifPermits !== false;
  } catch {
    return true;
  }
}

async function rebuild(): Promise<void> {
  const mod = notifications();
  if (!mod) return;
  const old = await mod.getAllScheduledNotificationsAsync();
  await Promise.all(old.filter((n) => n.identifier.startsWith(MINE)).map((n) => mod.cancelScheduledNotificationAsync(n.identifier)));
  if (!(await wanted()) || !(await mod.getPermissionsAsync()).granted) return;
  if (Platform.OS === "android") {
    await mod.setNotificationChannelAsync(CHANNEL, { name: "Permisos de setas", importance: mod.AndroidImportance.DEFAULT });
  }
  for (const r of permitReminders(wallet, new Date())) {
    if (r.at.getTime() <= Date.now() + 5000) continue;
    try {
      await mod.scheduleNotificationAsync({
        identifier: r.id,
        content: { title: r.title, body: r.body, data: { open: "permits" } },
        trigger: { type: mod.SchedulableTriggerInputTypes.DATE, date: r.at, channelId: CHANNEL },
      });
    } catch {
      // un aviso suelto que falle no impide programar los siguientes
    }
  }
}

/** Sin `permits`, con los últimos que se vieron. Uno detrás de otro: dos a la vez dejarían avisos repetidos */
export function refreshPermitNotices(permits?: PermitRecord[]): Promise<void> {
  if (permits) wallet = permits;
  const run = queue.then(rebuild, rebuild).catch(() => {});
  queue = run;
  return run;
}

/** Pide permiso al teléfono. Se llama al guardar un permiso o al encender el interruptor, no al abrir la app */
export async function askForPermitNotices(): Promise<boolean> {
  const mod = notifications();
  if (!mod || !(await wanted())) return false;
  try {
    const now = await mod.getPermissionsAsync();
    return now.granted || (now.canAskAgain && (await mod.requestPermissionsAsync()).granted);
  } catch {
    return false;
  }
}

/** Tocar un aviso lleva a la cartera (en marcha o al abrir la app). Devuelve cómo dejar de escuchar */
export function onPermitNoticeTap(open: () => void): () => void {
  const mod = notifications();
  if (!mod) return () => {};
  let active = true;
  if (typeof mod.getLastNotificationResponseAsync === "function") {
    mod.getLastNotificationResponseAsync()
      .then((r) => {
        if (active && r?.notification.request.content.data?.open === "permits") open();
      })
      .catch(() => {});
  }
  const sub = mod.addNotificationResponseReceivedListener((r) => {
    if (r.notification.request.content.data?.open === "permits") open();
  });
  return () => {
    active = false;
    sub.remove();
  };
}
