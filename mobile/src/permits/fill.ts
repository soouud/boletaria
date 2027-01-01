import portals from "./portals.json";

/** Los datos del titular. Viven solo en el teléfono: ver holder.ts */
export interface PermitHolder {
  nombre: string;
  apellidos: string;
  dni: string;
  correo: string;
  movil: string;
  cp: string;
}

export interface PermitPortal {
  hosts: string[];
  fields: Record<string, string>;
  left: string;
  before?: string;
}

export interface FillResult {
  filled: number;
  kept: number;
}

/** Solo estas webs, y solo por https. La lista va dentro de la app: ni el servidor puede añadir otra */
export function portalFor(url: string): PermitPortal | null {
  const host = /^https:\/\/([^/:?#]+)/i.exec(url || "")?.[1]?.toLowerCase();
  if (!host) return null;
  return (portals as unknown as PermitPortal[]).find((p) => p.hosts.includes(host)) || null;
}

/** La letra del DNI o del NIE. Un pasaporte no la tiene: entonces no se puede saber */
export function dniLooksWrong(raw: string): boolean {
  const m = /^([XYZ]?)(\d{7,8})([A-Z])$/.exec(cleanDni(raw));
  if (!m) return /^\d/.test(cleanDni(raw));
  const num = Number(({ X: "0", Y: "1", Z: "2" } as Record<string, string>)[m[1]] ?? "") * 10 ** m[2].length + Number(m[2]);
  return "TRWAGMYFPDXBNJZSQVHLCKE"[num % 23] !== m[3];
}

export function cleanDni(raw: string): string {
  return String(raw || "").toUpperCase().replace(/[^A-Z0-9]/g, "");
}

/** 2027-10-02 ↔ 02/10/2027 */
export function dayToSpanish(iso: string): string {
  return iso.slice(0, 10).split("-").reverse().join("/");
}

export function dayFromSpanish(text: string): string | null {
  const m = /^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})$/.exec(text.trim());
  if (!m) return null;
  const iso = `${m[3]}-${m[2].padStart(2, "0")}-${m[1].padStart(2, "0")}`;
  const day = new Date(`${iso}T12:00:00Z`);
  return !Number.isNaN(day.getTime()) && day.toISOString().slice(0, 10) === iso ? iso : null;
}

function values(holder: PermitHolder, dateIso: string): Record<string, string> {
  const phone = holder.movil.replace(/\D/g, "");
  return {
    nombre: holder.nombre.trim(),
    apellidos: holder.apellidos.trim(),
    completo: `${holder.nombre.trim()} ${holder.apellidos.trim()}`.trim(),
    dni: cleanDni(holder.dni),
    correo: holder.correo.trim(),
    movil: phone.length === 11 && phone.startsWith("34") ? phone.slice(2) : phone,
    cp: holder.cp.replace(/\D/g, ""),
    dia: dayToSpanish(dateIso),
  };
}

/**
 * Lo que se ejecuta dentro de la página oficial cuando se toca «Rellenar mis datos».
 * Escribe en las casillas de esa web, por su nombre. No pulsa ningún botón, no acepta condiciones, no lee nada de la
 * página y no cambia lo que ya esté escrito. Si la página no es la esperada, no hace nada.
 */
export function fillScript(portal: PermitPortal, holder: PermitHolder, dateIso: string): string {
  const all = values(holder, dateIso);
  const todo = Object.entries(portal.fields)
    .map(([name, key]) => [name, all[key] || ""])
    .filter(([, value]) => value);
  return `(function () {
  var hosts = ${JSON.stringify(portal.hosts)}, todo = ${JSON.stringify(todo)}, filled = 0, kept = 0;
  if (location.protocol !== "https:" || hosts.indexOf(location.hostname) < 0 || window.top !== window) return;
  todo.forEach(function (t) {
    var star = t[0].indexOf("*"), start = star < 0 ? t[0] : t[0].slice(0, star);
    var box = Array.prototype.find.call(document.querySelectorAll("input, textarea"), function (e) {
      var same = star < 0 ? e.name === start : String(e.name).indexOf(start) === 0;
      return same && !e.readOnly && !e.disabled && !/^(hidden|checkbox|radio|submit|button|file)$/i.test(String(e.type || "")) && e.getClientRects().length > 0;
    });
    if (!box) return;
    if (box.value && box.value !== t[1]) { kept += 1; return; }
    var proto = box.tagName === "TEXTAREA" ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(proto, "value").set.call(box, t[1]);
    ["input", "change"].forEach(function (n) { box.dispatchEvent(new Event(n, { bubbles: true })); });
    box.style.outline = "3px solid #2EA374";
    filled += 1;
  });
  if (window.ReactNativeWebView) window.ReactNativeWebView.postMessage(JSON.stringify({ type: "permit-filled", filled: filled, kept: kept }));
})(); true;`;
}

/** Lo que llega de la página no es de fiar: solo se aceptan dos números */
export function readFillResult(raw: string): FillResult | null {
  try {
    const msg = JSON.parse(raw);
    if (msg?.type !== "permit-filled") return null;
    const n = (v: unknown) => Math.max(0, Math.min(20, Math.trunc(Number(v)) || 0));
    return { filled: n(msg.filled), kept: n(msg.kept) };
  } catch {
    return null;
  }
}
