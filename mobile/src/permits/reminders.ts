import type { PermitRecord } from "../types";

/** Un aviso que el propio teléfono enseña en su momento, aunque no haya cobertura */
export interface PermitReminder {
  id: string;
  title: string;
  body: string;
  at: Date;
}

const DAYS = ["domingo", "lunes", "martes", "miércoles", "jueves", "viernes", "sábado"];
const MONTHS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];
const SHORT_DAYS = 7;
const MOST = 30; // el iPhone no guarda más de 64 por aplicación

/** El día en la hora del teléfono; null si la fecha no se entiende */
function day(iso?: string | null, hour = 12): Date | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso || ""));
  if (!m) return null;
  const d = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]), hour);
  return d.getMonth() === Number(m[2]) - 1 ? d : null;
}

const daysBetween = (a: Date, b: Date) =>
  Math.round((Date.UTC(b.getFullYear(), b.getMonth(), b.getDate()) - Date.UTC(a.getFullYear(), a.getMonth(), a.getDate())) / 86400000);

const words = (d: Date) => `${DAYS[d.getDay()]} ${d.getDate()} de ${MONTHS[d.getMonth()]}`;

function shifted(d: Date, days: number, hour: number): Date {
  return new Date(d.getFullYear(), d.getMonth(), d.getDate() + days, hour);
}

/**
 * Qué avisar y cuándo:
 * - permiso de uno a siete días: la tarde de antes, para no olvidarlo en casa, y la mañana del último día si dura más de uno;
 * - permiso largo: una semana antes de caducar y la mañana del último día.
 */
export function permitReminders(permits: PermitRecord[], now: Date): PermitReminder[] {
  const out: PermitReminder[] = [];
  for (const p of permits) {
    const last = day(p.valid_to);
    if (p.is_demo || !last) continue;
    const first = day(p.valid_from) || last;
    const long = daysBetween(first, last) + 1;
    if (long < 1) continue;
    const name = p.coto_name || "tu coto";
    const add = (kind: string, at: Date, title: string, body: string) => {
      if (at > now) out.push({ id: `permiso-${p.id}-${kind}`, title, body, at });
    };
    if (long >= 1 && long <= SHORT_DAYS) {
      const span = long === 1 ? `Vale solo el ${words(first)}.` : `Vale hasta el ${words(last)}.`;
      add("antes", shifted(first, -1, 19), long === 1 ? "Mañana tienes permiso" : "Mañana empieza tu permiso", `${name}. ${span} Lleva el original y el DNI.`);
    } else {
      add("semana", shifted(last, -7, 10), "Tu permiso caduca en una semana", `${name}. Vale hasta el ${words(last)}.`);
    }
    if (long !== 1) add("ultimo", shifted(last, 0, 8), "Hoy es el último día de tu permiso", `${name}. Si vas a volver, tendrás que sacar otro.`);
  }
  return out.sort((a, b) => a.at.getTime() - b.at.getTime()).slice(0, MOST);
}

export type PermitTone = "valid" | "soon" | "expired" | "demo";

/** La etiqueta de la cartera */
export function permitStatus(p: PermitRecord, now: Date): { label: string; tone: PermitTone } {
  if (p.is_demo) return { label: "Muestra", tone: "demo" };
  const last = day(p.valid_to);
  const first = day(p.valid_from);
  if (last) {
    const left = daysBetween(now, last);
    if (left < 0) return { label: "Caducado", tone: "expired" };
    if (first && daysBetween(now, first) > 0) {
      return { label: daysBetween(now, first) === 1 ? "Empieza mañana" : `Empieza el ${words(first)}`, tone: "valid" };
    }
    if (left === 0) return { label: "Hoy es el último día", tone: "soon" };
    if (left === 1) return { label: "Caduca mañana", tone: "soon" };
    if (left <= 7) return { label: `Caduca en ${left} días`, tone: "soon" };
  }
  return { label: "Vigente", tone: "valid" };
}
