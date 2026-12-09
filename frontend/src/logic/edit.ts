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

function pad(text: string): string {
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
  const start = pad(edit.start);
  const end = pad(edit.end);
  if (start !== session.start_time) data.start = `${session.date} ${start}:00`;
  if (end !== "" && end !== session.end_time)
    data.end = `${session.date} ${end}:00`;
  if (edit.note !== session.note) data.note = edit.note;
  return Object.keys(data).length > 1 ? data : null;
}

/** A message for the screen from whatever a failed call threw. */
export function errorMessage(
  err: unknown,
  _localize?: (key: string, values?: Record<string, unknown>) => string,
): string {
  if (typeof err === "string" && err) return err;
  if (err instanceof Error && err.message) return err.message;
  if (typeof err === "object" && err !== null) {
    const message = (err as { message?: unknown }).message;
    if (typeof message === "string" && message) return message;
  }
  return "Unbekannter Fehler";
}
