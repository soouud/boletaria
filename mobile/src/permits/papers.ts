import { Directory, File, Paths } from "expo-file-system";
import type { PermitRecord } from "../types";

/**
 * Copia en el teléfono del PDF o la foto de cada permiso: en el monte no suele haber cobertura.
 * Solo los que valen hoy o más adelante. Se borran al quitarlos de la cartera y al cerrar sesión.
 */
const folder = () => new Directory(Paths.document, "permisos");

/** El nombre lleva la fecha del documento: si se cambia el PDF, la copia vieja deja de valer */
export function paperName(p: PermitRecord): string | null {
  if (!p.has_document || p.is_demo || !/^[\w-]{1,60}$/.test(p.id)) return null;
  const ext = /^\.[a-z0-9]{2,5}$/.test(p.document_ext || "") ? p.document_ext : ".pdf";
  return `${p.id}_${String(p.document_at || "").replace(/\D/g, "") || "0"}${ext}`;
}

export function localPaper(p: PermitRecord): File | null {
  const name = paperName(p);
  try {
    const file = name ? new File(folder(), name) : null;
    return file?.exists ? file : null;
  } catch {
    return null;
  }
}

/** Lo baja a un fichero aparte y lo mueve al final: si se corta a medias, no queda un PDF roto */
export async function fetchPaper(p: PermitRecord, baseUrl: string, token: string | null): Promise<File | null> {
  const saved = localPaper(p);
  const name = paperName(p);
  if (saved || !name) return saved;
  const dir = folder();
  dir.create({ intermediates: true, idempotent: true });
  const part = new File(dir, `${name}.part`);
  await File.downloadFileAsync(`${baseUrl.replace(/\/+$/, "")}/api/account/permits/${encodeURIComponent(p.id)}/document`, part, {
    idempotent: true,
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  await part.move(new File(dir, name));
  return localPaper(p);
}

let queue: Promise<unknown> = Promise.resolve();

/** Deja en el teléfono justo los de la cartera. Uno detrás de otro, y si uno falla se intenta con los demás */
export function keepPapers(permits: PermitRecord[], baseUrl: string, token: string | null, today: string): Promise<void> {
  const run = queue.then(async () => {
    const wanted = permits.filter((p) => paperName(p) && !(p.valid_to && p.valid_to < today));
    const names = new Set(wanted.map(paperName));
    const dir = folder();
    if (dir.exists) {
      dir.list().forEach((f) => {
        if (f instanceof File && !names.has(f.name)) f.delete();
      });
    }
    for (const p of wanted) await fetchPaper(p, baseUrl, token).catch(() => null);
  });
  queue = run.catch(() => {});
  return run.catch(() => {});
}

export async function forgetPapers(): Promise<void> {
  const run = queue.then(() => {
    const dir = folder();
    if (dir.exists) dir.delete();
  });
  queue = run.catch(() => {});
  await run.catch(() => {});
}
