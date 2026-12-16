const DAY_MS = 86400000;
const utc = (iso: string) => {
  const [y, m, d] = iso.split("-").map(Number);
  return Date.UTC(y, m - 1, d);
};
export function addDays(iso: string, days: number): string {
  return new Date(utc(iso) + days * DAY_MS).toISOString().slice(0, 10);
}
export function daysBetween(first: string, last: string): number {
  return Math.round((utc(last) - utc(first)) / DAY_MS);
}
export function shiftWeek(weekStart: string, weeks: number): string {
  return addDays(weekStart, 7 * weeks);
}
export function isCurrentWeek(weekStart: string, today: string): boolean {
  return today >= weekStart && today < shiftWeek(weekStart, 1);
}
