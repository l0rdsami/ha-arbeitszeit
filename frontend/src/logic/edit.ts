import type { SessionView } from "../types";
import { formatHours } from "./format";
import { addDays, daysBetween } from "./week";
export interface Draft {
  start?: string;
  startDay?: number;
  end?: string;
  endDay?: number;
  note?: string;
  hours?: string;
  credit?: boolean;
  nextDay?: boolean;
}
const TIME = /^(\d{1,2})[:.]?(\d{2})$/;
export function parseTime(text: string): string | null {
  const [, hours, minutes] = TIME.exec(text.trim()) ?? [];
  if (!minutes || Number(hours) > 23 || Number(minutes) > 59) return null;
  return `${hours.padStart(2, "0")}:${minutes}`;
}
export function validTime(text: string): boolean {
  return parseTime(text) !== null;
}
export function endDate(date: string, start: string, end: string): string {
  return end < start ? addDays(date, 1) : date;
}
const read = (text: string | undefined, stored: string) =>
  text === undefined ? stored : (parseTime(text) ?? text);
export function chosenDays(session: SessionView, draft: Draft) {
  const stored =
    session.end_date === null
      ? undefined
      : daysBetween(session.date, session.end_date);
  const start = draft.startDay ?? 0;
  const before =
    draft.end !== undefined &&
    validTime(draft.end) &&
    read(draft.end, "") < read(draft.start, session.start_time);
  const following = before && (stored === undefined || stored === start);
  const end = draft.endDay ?? (following ? start + 1 : (stored ?? start));
  return { start, end, stored: stored ?? 0, before };
}
export function buildEditSession(
  session: SessionView,
  draft: Draft,
): Record<string, unknown> | null {
  const data: Record<string, unknown> = { session_id: session.id };
  const days = chosenDays(session, draft);
  const stamp = (day: number, time: string) =>
    `${addDays(session.date, day)} ${time}:00`;
  if (draft.start !== undefined || draft.startDay !== undefined) {
    const value = stamp(days.start, read(draft.start, session.start_time));
    if (value !== stamp(0, session.start_time)) data.start = value;
  }
  if (draft.end !== undefined || draft.endDay !== undefined) {
    const time = read(draft.end, session.end_time ?? "");
    const value = stamp(days.end, time);
    const stored =
      session.end_time === null ? "" : stamp(days.stored, session.end_time);
    if (time !== "" && value !== stored) data.end = value;
  }
  if (draft.note !== undefined && draft.note !== session.note)
    data.note = draft.note;
  return Object.keys(data).length > 1 ? data : null;
}
export function retimed(session: SessionView, draft: Draft): boolean {
  const data = buildEditSession(session, draft);
  return data !== null && ("start" in data || "end" in data);
}
export function duration(
  days: number,
  start: string,
  end: string,
): string | null {
  const from = parseTime(start);
  const to = parseTime(end);
  if (from === null || to === null) return null;
  const minutes = (time: string) =>
    Number(time.slice(0, 2)) * 60 + Number(time.slice(3));
  const total = days * 1440 + minutes(to) - minutes(from);
  return total > 0 ? formatHours(total / 60) : null;
}
export function employerText(minutes: number | null): string {
  return minutes === null ? "" : formatHours(minutes / 60);
}
export function creditsNextDay(session: SessionView): boolean | undefined {
  return session.credit_date === null
    ? undefined
    : session.credit_date !== session.date;
}
export function buildEinsatz(
  session: SessionView,
  draft: Draft,
): Record<string, unknown> | null {
  const data: Record<string, unknown> = { session_id: session.id };
  if (draft.credit !== undefined && draft.credit === session.no_credit)
    data.no_credit = !draft.credit;
  const hours = draft.hours?.trim();
  if (hours !== undefined && hours !== employerText(session.employer_minutes)) {
    if (hours === "") data.clear_employer_credit = true;
    else data.employer_credit_hours = hours;
  }
  const choosable =
    session.crosses_cutoff && !session.too_long && !retimed(session, draft);
  if (
    choosable &&
    draft.nextDay !== undefined &&
    draft.nextDay !== creditsNextDay(session)
  )
    data.credit_next_day = draft.nextDay;
  return Object.keys(data).length > 1 ? data : null;
}
const DOMAIN = "arbeitszeit";
const PREFIX = "Validation error: ";
export function errorMessage(
  err: unknown,
  localize?: (key: string, values?: Record<string, unknown>) => string,
): string {
  if (typeof err === "string" && err) return err;
  if (err instanceof Error && err.message) return err.message;
  if (typeof err === "object" && err !== null) {
    const error = err as {
      message?: unknown;
      translation_domain?: unknown;
      translation_key?: unknown;
      translation_placeholders?: Record<string, unknown>;
    };
    if (
      localize &&
      error.translation_domain === DOMAIN &&
      typeof error.translation_key === "string"
    ) {
      const text = localize(
        `component.${DOMAIN}.exceptions.${error.translation_key}.message`,
        error.translation_placeholders ?? {},
      );
      if (text) return text;
    }
    if (typeof error.message === "string" && error.message) {
      return error.message.startsWith(PREFIX)
        ? error.message.slice(PREFIX.length)
        : error.message;
    }
  }
  return "Unbekannter Fehler";
}
