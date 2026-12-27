import type { SessionView } from "../types";
import { formatHours, weekdayName } from "./format";
import { addDays, daysBetween } from "./week";
export interface Draft {
  start?: string;
  startDay?: number;
  end?: string;
  endDay?: number;
  note?: string;
  hours?: string;
  credit?: boolean;
}
const TIME = /^(\d{1,2})[:.]?(\d{2})$/;
const HOUR = /^\d{1,2}$/;
export function parseTime(text: string): string | null {
  const typed = text.trim();
  if (HOUR.test(typed))
    return Number(typed) > 23 ? null : `${typed.padStart(2, "0")}:00`;
  const [, hours, minutes] = TIME.exec(typed) ?? [];
  if (!minutes || Number(hours) > 23 || Number(minutes) > 59) return null;
  return `${hours.padStart(2, "0")}:${minutes}`;
}
const CLOCK = /^([+-])?(\d+):(\d{2})$/;
const DECIMAL = /^([+-])?(?:(\d+)(?:[.,](\d+))?|[.,](\d+))$/;
export function hourMinutes(text: string): number | null {
  const typed = text.trim().replace("\u2212", "-");
  const clock = CLOCK.exec(typed);
  if (clock) {
    const sign = clock[1] === "-" ? -1 : 1;
    return Number(clock[3]) > 59
      ? null
      : sign * (Number(clock[2]) * 60 + Number(clock[3]));
  }
  const decimal = DECIMAL.exec(typed);
  if (!decimal) return null;
  const [, sign, whole = "0", fraction, bare] = decimal;
  const digits = fraction ?? bare ?? "0";
  const scale = 10n ** BigInt(digits.length);
  const part = (BigInt(digits) * 120n + scale) / (2n * scale);
  const minutes = Number(BigInt(whole) * 60n + part);
  return sign === "-" ? -minutes : minutes;
}
export function hoursPreview(text: string, max = Infinity): string | null {
  const minutes = hourMinutes(text);
  if (minutes === null || minutes < 0) return null;
  if (minutes > max * 60) return null;
  const shown = formatHours(minutes / 60);
  return shown === text.trim() ? null : shown;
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
  const back =
    !before &&
    draft.end !== undefined &&
    validTime(draft.end) &&
    stored === start + 1 &&
    (session.end_time ?? "") < session.start_time;
  const kept = back ? start : (stored ?? start);
  const end = draft.endDay ?? (following ? start + 1 : kept);
  return { start, end, stored: stored ?? 0, before };
}
export function changes(
  session: SessionView,
  draft: Draft,
): Record<string, unknown> {
  const data: Record<string, unknown> = {};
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
  if (session.kind !== "einsatz") return data;
  if (draft.credit === session.no_credit) data.no_credit = !draft.credit;
  const hours = draft.hours?.trim();
  if (hours !== undefined && hours !== employerText(session.employer_minutes)) {
    if (hours === "") data.clear_employer_credit = true;
    else data.employer_credit_hours = hours;
    if (hours && draft.credit !== undefined) data.no_credit = !draft.credit;
  }
  if (hours && draft.credit === undefined && session.no_credit)
    data.no_credit = false;
  return data;
}
export function retimed(session: SessionView, draft: Draft): boolean {
  const data = changes(session, draft);
  return "start" in data || "end" in data;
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

export interface Conflict {
  field: string;
  stored: unknown;
}
export interface Clash extends Conflict {
  mine: unknown;
}
const stamped = (date: string | null, time: string | null) =>
  date === null || time === null ? "" : `${date} ${time}:00`;
interface Field {
  label: string;
  draft: (keyof Draft)[];
  opened: (session: SessionView) => unknown;
}
const FIELDS: Record<string, Field> = {
  start: {
    label: "Der Beginn wurde",
    draft: ["start", "startDay"],
    opened: (s) => stamped(s.date, s.start_time),
  },
  end: {
    label: "Das Ende wurde",
    draft: ["end", "endDay"],
    opened: (s) => stamped(s.end_date, s.end_time),
  },
  note: { label: "Die Notiz wurde", draft: ["note"], opened: (s) => s.note },
  no_credit: {
    label: "Die Anrechnung wurde",
    draft: ["credit"],
    opened: (s) => s.no_credit,
  },
  employer_minutes: {
    label: "Die Stunden laut Arbeitgeber wurden",
    draft: ["hours"],
    opened: (s) => s.employer_minutes,
  },
};
export const draftKeys = (field: string) => FIELDS[field].draft;
const fieldOf = (key: string) => (key in FIELDS ? key : "employer_minutes");
export const buildShown = (
  opened: SessionView,
  data: Record<string, unknown>,
  rebased: Record<string, unknown>,
) =>
  Object.fromEntries(
    Object.keys(data)
      .map(fieldOf)
      .map((f) => [f, f in rebased ? rebased[f] : FIELDS[f].opened(opened)]),
  );
export function mineOf(field: string, data: Record<string, unknown>): unknown {
  if (field === "employer_minutes")
    return data.clear_employer_credit ? null : data.employer_credit_hours;
  return data[field];
}
export function showValue(
  session: SessionView,
  field: string,
  value: unknown,
): string {
  if (field === "start" || field === "end") {
    const text = String(value);
    if (text === "") return "leer";
    const day = text.slice(0, 10);
    const time = text.slice(11, 16);
    return day === session.date ? time : `${weekdayName(day)} ${time}`;
  }
  if (field === "note") return `„${String(value)}“`;
  if (field === "no_credit") return value ? "nicht anrechnen" : "anrechnen";
  if (value === null || value === "") return "leer";
  return typeof value === "number" ? formatHours(value / 60) : String(value);
}
export const conflictText = (session: SessionView, c: Conflict) =>
  `${FIELDS[c.field].label} inzwischen auf ${showValue(session, c.field, c.stored)} geändert.`;
