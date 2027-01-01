/**
 * Días de la semana en que no se puede coger setas: en La Rioja, lunes y martes, salvo festivos.
 * La regla vive en el servidor (src/boletus_madrid/closed_days.py); aquí se repite para avisar también sin conexión.
 * Un festivo móvil (Jueves y Viernes Santo) nunca cae en lunes ni martes. tests/test_closed_days.py vigila que coincidan.
 */
const CLOSED_WEEKDAYS: Record<string, { region: string; weekdays: number[] }> = {
  rioja_cameros: { region: "La Rioja", weekdays: [1, 2] }, // getUTCDay(): 1 = lunes
};
const HOLIDAYS = ["01-01", "01-06", "05-01", "06-09", "08-15", "10-12", "11-01", "12-06", "12-08", "12-25"];
const DAYS = ["domingo", "lunes", "martes", "miércoles", "jueves", "viernes", "sábado"];
const MONTHS = [
  "enero", "febrero", "marzo", "abril", "mayo", "junio",
  "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
];

export interface ClosedDay {
  text: string;
  nextOpen: string;
  nextOpenText: string;
}

const parse = (iso: string) => new Date(`${iso.slice(0, 10)}T00:00:00Z`);
const words = (d: Date) => `${DAYS[d.getUTCDay()]} ${d.getUTCDate()} de ${MONTHS[d.getUTCMonth()]}`;
const isClosed = (d: Date, weekdays: number[]) =>
  weekdays.includes(d.getUTCDay()) && !HOLIDAYS.includes(d.toISOString().slice(5, 10));

export function closedDay(zoneId: string | undefined, iso: string | undefined): ClosedDay | null {
  const rule = zoneId ? CLOSED_WEEKDAYS[zoneId] : undefined;
  if (!rule || !iso) return null;
  const day = parse(iso);
  if (Number.isNaN(day.getTime()) || !isClosed(day, rule.weekdays)) return null;
  const next = new Date(day);
  while (isClosed(next, rule.weekdays)) next.setUTCDate(next.getUTCDate() + 1);
  return {
    text: `El ${words(day)} no se puede ir. En ${rule.region} no se puede coger setas los lunes ni los martes, salvo festivos.`,
    nextOpen: next.toISOString().slice(0, 10),
    nextOpenText: words(next),
  };
}
