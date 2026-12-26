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
  nextDay?: boolean;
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
export function hoursPreview(
  text: string,
  negative: boolean,
  max = Infinity,
): string | null {
  const minutes = hourMinutes(text);
  if (minutes === null || (minutes < 0 && !negative)) return null;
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

export interface Conflict {
  field: string;
  stored: unknown;
}
export interface Clash extends Conflict {
  mine: unknown;
}
const OWN: Record<string, (keyof Draft)[]> = {
  start: ["start", "startDay"],
  end: ["end", "endDay"],
  note: ["note"],
  no_credit: ["credit"],
  employer_minutes: ["hours"],
  credit_next_day: ["nextDay"],
};
export const draftKeys = (field: string): (keyof Draft)[] => OWN[field] ?? [];
const FIELD_OF: Record<string, string> = {
  start: "start",
  end: "end",
  note: "note",
  no_credit: "no_credit",
  employer_credit_hours: "employer_minutes",
  clear_employer_credit: "employer_minutes",
  credit_next_day: "credit_next_day",
};
const stamped = (date: string | null, time: string | null) =>
  date === null || time === null ? "" : `${date} ${time}:00`;
export function openedValue(session: SessionView, field: string): unknown {
  if (field === "start") return stamped(session.date, session.start_time);
  if (field === "end") return stamped(session.end_date, session.end_time);
  if (field === "note") return session.note;
  if (field === "no_credit") return session.no_credit;
  if (field === "employer_minutes") return session.employer_minutes;
  return creditsNextDay(session) ?? null;
}
export function buildShown(
  opened: SessionView,
  data: Record<string, unknown>,
  rebased: Record<string, unknown>,
): Record<string, unknown> {
  const fields = new Set(
    Object.keys(data)
      .map((key) => FIELD_OF[key])
      .filter(Boolean),
  );
  return Object.fromEntries(
    [...fields].map((f) => [
      f,
      f in rebased ? rebased[f] : openedValue(opened, f),
    ]),
  );
}
export function mineOf(field: string, data: Record<string, unknown>): unknown {
  if (field === "employer_minutes")
    return data.clear_employer_credit ? null : data.employer_credit_hours;
  return data[field];
}
const LABEL: Record<string, string> = {
  start: "Der Beginn wurde",
  end: "Das Ende wurde",
  note: "Die Notiz wurde",
  no_credit: "Die Anrechnung wurde",
  employer_minutes: "Die Stunden laut Arbeitgeber wurden",
  credit_next_day: "Der Anrechnungstag wurde",
};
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
  if (field === "employer_minutes") {
    if (value === null || value === "") return "leer";
    return typeof value === "number" ? formatHours(value / 60) : String(value);
  }
  if (value === null || value === undefined) return "offen";
  return weekdayName(addDays(session.date, value ? 1 : 0));
}
export const conflictText = (session: SessionView, c: Conflict) =>
  `${LABEL[c.field]} inzwischen auf ${showValue(session, c.field, c.stored)} geändert.`;
