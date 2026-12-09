import type { SessionView } from "../types";

export interface Edit {
  start: string;
  end: string;
  note: string;
}
export function validTime(_text: string): boolean {
  return false;
}
export function buildEditSession(
  _session: SessionView,
  _edit: Edit,
): Record<string, unknown> | null {
  return null;
}
export function errorMessage(_err: unknown): string {
  return "";
}
