const WEEKDAYS = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];

const pad = (n: number) => String(n).padStart(2, "0");

function minutes(hours: number): number {
  return Math.round(hours * 60);
}

/** 7.25 -> "7:15" (rounded to whole minutes). */
export function formatHours(hours: number): string {
  const total = Math.abs(minutes(hours));
  const text = `${Math.floor(total / 60)}:${pad(total % 60)}`;
  return minutes(hours) < 0 ? `−${text}` : text;
}

/** Signed difference: "+0:12", "−0:40", "±0:00". */
export function formatDelta(hours: number): string {
  const total = minutes(hours);
  if (total === 0) return "±0:00";
  return `${total > 0 ? "+" : ""}${formatHours(hours)}`;
}

/** 0 = Monday. */
export function weekdayShort(index: number): string {
  return WEEKDAYS[index] ?? "";
}

/** "2026-12-07" -> "07.12." */
export function formatDay(iso: string): string {
  const [, month, day] = iso.split("-");
  return `${day}.${month}.`;
}

function isoWeek(iso: string): number {
  const [y, m, d] = iso.split("-").map(Number);
  const date = new Date(Date.UTC(y, m - 1, d));
  const weekday = date.getUTCDay() || 7;
  date.setUTCDate(date.getUTCDate() + 4 - weekday); // the Thursday of the week
  const yearStart = Date.UTC(date.getUTCFullYear(), 0, 1);
  return Math.ceil(((date.getTime() - yearStart) / 86400000 + 1) / 7);
}

/** "KW 50 · 07.12.–13.12.2026" */
export function weekLabel(start: string, end: string): string {
  return `KW ${isoWeek(start)} · ${formatDay(start)}–${formatDay(end)}${end.slice(0, 4)}`;
}

/** 0 = Monday weekday of an ISO date. */
export function weekdayIndex(iso: string): number {
  const [y, m, d] = iso.split("-").map(Number);
  return (new Date(Date.UTC(y, m - 1, d)).getUTCDay() + 6) % 7;
}

/** An ISO instant as local date and HH:MM in `timeZone` (default: the browser's). */
export function localParts(
  iso: string,
  timeZone?: string,
): { date: string; time: string } {
  const text = new Intl.DateTimeFormat("sv-SE", {
    timeZone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).format(new Date(iso));
  const [date, time] = text.split(" ");
  return { date, time };
}
