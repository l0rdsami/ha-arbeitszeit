import type { Figures } from "../types";
const WEEKDAYS = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];
const WEEKDAY_NAMES = [
  "Montag",
  "Dienstag",
  "Mittwoch",
  "Donnerstag",
  "Freitag",
  "Samstag",
  "Sonntag",
];
const MONTHS = [
  "Januar",
  "Februar",
  "März",
  "April",
  "Mai",
  "Juni",
  "Juli",
  "August",
  "September",
  "Oktober",
  "November",
  "Dezember",
];
const pad = (n: number) => String(n).padStart(2, "0");
function minutes(hours: number): number {
  return Math.round(hours * 60);
}
export function formatHours(hours: number): string {
  const total = Math.abs(minutes(hours));
  const text = `${Math.floor(total / 60)}:${pad(total % 60)}`;
  return minutes(hours) < 0 ? `−${text}` : text;
}
export const hoursUnit = (hours: number): string =>
  `${formatHours(hours)}\u00a0h`;
export function weekdayShort(index: number): string {
  return WEEKDAYS[index] ?? "";
}
export function formatDay(iso: string, today?: string): string {
  const [year, month, day] = iso.split("-");
  const shown = today === undefined || year === today.slice(0, 4) ? "" : year;
  return `${day}.${month}.${shown}`;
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
export function einsatzLine(figures: Figures): string {
  const { worked_h, credit_h, estimated_h, target_h } = figures;
  if (!credit_h) return target_h ? `von ${hoursUnit(target_h)} Soll` : "";
  const sum = worked_h + credit_h;
  const all = target_h
    ? `${formatHours(sum)} von ${hoursUnit(target_h)}`
    : hoursUnit(sum);
  const guess = estimated_h
    ? ` · davon ${hoursUnit(estimated_h)} geschätzt`
    : "";
  return `Mit Einsatz ${all}${guess}`;
}
export function weekdayIndex(iso: string): number {
  const [y, m, d] = iso.split("-").map(Number);
  return (new Date(Date.UTC(y, m - 1, d)).getUTCDay() + 6) % 7;
}
export function weekdayName(iso: string): string {
  return WEEKDAY_NAMES[weekdayIndex(iso)];
}
export function rangeLabel(start: string, end: string, today: string): string {
  const [first, last] = [start, end].map((iso) => iso.split("-").map(Number));
  const month = (date: number[]) => MONTHS[date[1] - 1];
  const from =
    first[1] === last[1] ? `${first[2]}.` : `${first[2]}. ${month(first)}`;
  const separator = first[1] === last[1] ? "–" : " – ";
  const year = end.slice(0, 4) === today.slice(0, 4) ? "" : ` ${last[0]}`;
  return `${from}${separator}${last[2]}. ${month(last)}${year}`;
}
