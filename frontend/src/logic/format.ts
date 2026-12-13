const WEEKDAYS = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];
const pad = (n: number) => String(n).padStart(2, "0");
function minutes(hours: number): number {
  return Math.round(hours * 60);
}
export function formatHours(hours: number): string {
  const total = Math.abs(minutes(hours));
  const text = `${Math.floor(total / 60)}:${pad(total % 60)}`;
  return minutes(hours) < 0 ? `−${text}` : text;
}
export function formatDelta(hours: number): string {
  const total = minutes(hours);
  if (total === 0) return "±0:00";
  return `${total > 0 ? "+" : ""}${formatHours(hours)}`;
}
export function weekdayShort(index: number): string {
  return WEEKDAYS[index] ?? "";
}
export function formatDay(iso: string): string {
  const [, month, day] = iso.split("-");
  return `${day}.${month}.`;
}
function isoWeek(iso: string): number {
  const [y, m, d] = iso.split("-").map(Number);
  const date = new Date(Date.UTC(y, m - 1, d));
  const weekday = date.getUTCDay() || 7;
  date.setUTCDate(date.getUTCDate() + 4 - weekday);
  const yearStart = Date.UTC(date.getUTCFullYear(), 0, 1);
  return Math.ceil(((date.getTime() - yearStart) / 86400000 + 1) / 7);
}
export function weekLabel(start: string, end: string): string {
  return `KW ${isoWeek(start)} · ${formatDay(start)}–${formatDay(end)}${end.slice(0, 4)}`;
}
export function weekdayIndex(iso: string): number {
  const [y, m, d] = iso.split("-").map(Number);
  return (new Date(Date.UTC(y, m - 1, d)).getUTCDay() + 6) % 7;
}
