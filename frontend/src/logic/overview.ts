import type { OverviewData, OverviewWeek } from "../types";
import { formatHours } from "./format";
import { addDays } from "./week";
import { ABSENCE } from "../view/labels";

export interface Tile {
  word: string;
  spoken: string;
  style: "now" | "missing" | "open" | "off" | "done";
}

export const isRunning = (week: OverviewWeek, today: string) =>
  today >= week.week_start && today < addDays(week.week_start, 7);

export const isOpen = (week: OverviewWeek, today: string) =>
  !isRunning(week, today) && (week.open_h !== 0 || week.calls > 0);

export const openWeeks = ({ weeks, today }: OverviewData) =>
  weeks.filter((w) => isOpen(w, today)).reverse();

export function nextOpen(data: OverviewData, shown: string) {
  const open = openWeeks(data).filter((w) => w.week_start !== shown);
  return open.find((w) => w.week_start < shown) ?? open[0];
}

export function tileOf(week: OverviewWeek, today: string): Tile {
  const nothing = !week.worked_h && week.booked_h === null;
  if (isRunning(week, today))
    return { word: "läuft", spoken: "laufende Woche", style: "now" };
  if (week.worked_h && week.booked_h === null)
    return { word: "fehlt", spoken: "fehlt", style: "missing" };
  if (week.open_h) {
    const word = `${week.open_h > 0 ? "" : "+"}${formatHours(-week.open_h)}`;
    return { word, spoken: `${word} Stunden`, style: "open" };
  }
  if (week.calls)
    return { word: "Einsatz", spoken: "Einsatz offen", style: "open" };
  if (nothing && week.off) {
    const word = week.off === "frei" ? "frei" : (ABSENCE[week.off] ?? week.off);
    return { word, spoken: word, style: "off" };
  }
  if (nothing) return { word: "–", spoken: "keine Arbeit", style: "off" };
  return { word: "✓", spoken: "eingetragen", style: "done" };
}

export const monthOf = (week: OverviewWeek) =>
  addDays(week.week_start, 4).slice(0, 7);
