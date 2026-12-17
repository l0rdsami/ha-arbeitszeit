const DAY = 1440;
export interface Span {
  from: number;
  to: number;
}
export function axisFor(spans: Span[]): Span {
  return {
    from: Math.min(360, ...spans.map((s) => Math.floor(s.from / 60) * 60)),
    to: DAY,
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
export function clock(minute: number): string {
  const pad = (value: number) => String(value).padStart(2, "0");
  return `${pad(Math.floor(minute / 60))}:${pad(minute % 60)}`;
}
