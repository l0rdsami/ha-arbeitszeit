import type { BreakView, SessionView } from "../types";
import { daysBetween } from "./week";
const DAY = 1440;
export interface Span {
  from: number;
  to: number;
}
export function minutesOf(time: string): number {
  const [hours, minutes] = time.split(":").map(Number);
  return hours * 60 + minutes;
}
export function sessionSpan(
  session: SessionView,
  today: string,
  now: string,
): Span {
  const from = minutesOf(session.start_time);
  const running = session.end_date === null || session.end_time === null;
  const date = running ? today : session.end_date!;
  const time = running ? now : session.end_time!;
  const to = daysBetween(session.date, date) * DAY + minutesOf(time);
  return { from, to: Math.max(from, to) };
}
const wrap = (minutes: number) => (minutes + DAY) % DAY;
export function breakSpan(session: Span, brk: BreakView): Span {
  const start = minutesOf(brk.start_time);
  const from = session.from + wrap(start - session.from);
  return { from, to: from + wrap(minutesOf(brk.end_time) - start) };
}
export function axisFor(spans: Span[]): Span {
  return {
    from: Math.min(360, ...spans.map((s) => Math.floor(s.from / 60) * 60)),
    to: Math.max(DAY, ...spans.map((s) => Math.ceil(s.to / 60) * 60)),
  };
}
export function percent(minute: number, axis: Span): number {
  return ((minute - axis.from) / (axis.to - axis.from)) * 100;
}
export function place(span: Span, axis: Span): string {
  const left = percent(span.from, axis);
  const width = Math.max(percent(span.to, axis) - left, 0.8);
  return `left:${left.toFixed(2)}%;width:${width.toFixed(2)}%`;
}
