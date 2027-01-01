import * as SecureStore from "expo-secure-store";
import type { PermitHolder } from "./fill";

/**
 * Nombre, DNI y contacto para rellenar permisos. Se guardan cifrados en este teléfono (Keychain o Keystore),
 * no entran en las copias de seguridad de iCloud y nunca se mandan al servidor de Boletaria.
 */
const KEY = "boletaria_permit_holder_v1";
const ONLY_HERE = { keychainAccessible: SecureStore.WHEN_UNLOCKED_THIS_DEVICE_ONLY };

export const EMPTY_HOLDER: PermitHolder = { nombre: "", apellidos: "", dni: "", correo: "", movil: "", cp: "" };

export async function loadHolder(): Promise<PermitHolder | null> {
  try {
    const raw = await SecureStore.getItemAsync(KEY, ONLY_HERE);
    return raw ? { ...EMPTY_HOLDER, ...JSON.parse(raw) } : null;
  } catch {
    return null;
  }
}

export async function saveHolder(holder: PermitHolder): Promise<void> {
  await SecureStore.setItemAsync(KEY, JSON.stringify(holder), ONLY_HERE);
}

export async function forgetHolder(): Promise<void> {
  await SecureStore.deleteItemAsync(KEY, ONLY_HERE);
}
