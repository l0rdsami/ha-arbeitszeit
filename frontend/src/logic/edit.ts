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

/**
 * The `arbeitszeit.edit_session` data for what the user changed (exact local
 * times on the session's day), or null if nothing changed. Whether the times make
 * sense is the integration's call.
 */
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

/**
 * A message for the screen from whatever a failed call threw. A service
 * validation error carries the integration's translation key: that text, in the
 * user's language, wins over HA's English `message`.
 */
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

type Localize = (key: string, ...placeholders: string[]) => string;

/**
 * The German text of a failed service call: the integration's own exception text
 * (`translation_key`) through `localize`, else the message, never the English
 * "Validation error: ..." when a translation exists.
 */
export function translatedError(err: unknown, localize?: Localize): string {
  if (typeof err === "object" && err !== null && localize) {
    const e = err as {
      translation_key?: unknown;
      translation_domain?: unknown;
      translation_placeholders?: unknown;
    };
    if (typeof e.translation_key === "string") {
      const domain =
        typeof e.translation_domain === "string"
          ? e.translation_domain
          : "arbeitszeit";
      const placeholders =
        typeof e.translation_placeholders === "object" &&
        e.translation_placeholders !== null
          ? Object.entries(e.translation_placeholders).flatMap(([k, v]) => [
              k,
              String(v),
            ])
          : [];
      const text = localize(
        `component.${domain}.exceptions.${e.translation_key}.message`,
        ...placeholders,
      );
      if (text) return text;
    }
  }
  return errorMessage(err);
}
