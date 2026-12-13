import type { SessionView } from "../types";
export interface Edit {
  start: string;
  end: string;
  note: string;
}
const TIME = /^([01]?\d|2[0-3]):[0-5]\d$/;
export function validTime(text: string): boolean {
  return TIME.test(text);
}
export function padTime(text: string): string {
  return text.length === 4 ? `0${text}` : text;
}
export function buildEditSession(
  session: SessionView,
  edit: Edit,
): Record<string, unknown> | null {
  const data: Record<string, unknown> = { session_id: session.id };
  const start = padTime(edit.start);
  const end = padTime(edit.end);
  if (start !== session.start_time) data.start = `${session.date} ${start}:00`;
  if (end !== "" && end !== session.end_time)
    data.end = `${session.end_date ?? session.date} ${end}:00`;
  if (edit.note !== session.note) data.note = edit.note;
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
