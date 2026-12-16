import type { SessionView } from "../types";
import { formatHours } from "./format";
import { addDays, daysBetween } from "./week";
export interface Draft {
  start?: string;
  end?: string;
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
function sessionEndDate(session: SessionView, start: string, end: string) {
  const last = session.end_date;
  if (last === session.date) return last;
  if (last && daysBetween(session.date, last) > 1) return last;
  return endDate(session.date, start, end);
}
export function buildEditSession(
  session: SessionView,
  draft: Draft,
): Record<string, unknown> | null {
  const data: Record<string, unknown> = { session_id: session.id };
  const read = (text: string | undefined, stored: string) =>
    text === undefined ? stored : (parseTime(text) ?? text);
  const start = read(draft.start, session.start_time);
  const end = read(draft.end, session.end_time ?? "");
  if (start !== session.start_time) data.start = `${session.date} ${start}:00`;
  if (end !== "") {
    const date = sessionEndDate(session, start, end);
    if (end !== session.end_time || date !== session.end_date)
      data.end = `${date} ${end}:00`;
  }
  if (draft.note !== undefined && draft.note !== session.note)
    data.note = draft.note;
  return Object.keys(data).length > 1 ? data : null;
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
  const choosable = session.crosses_cutoff && !session.too_long;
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
