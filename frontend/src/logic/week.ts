const DAY_MS = 86400000;
export function addDays(iso: string, days: number): string {
  return new Date(Date.parse(iso) + days * DAY_MS).toISOString().slice(0, 10);
}
export function daysBetween(first: string, last: string): number {
  return (Date.parse(last) - Date.parse(first)) / DAY_MS;
}
export function shiftWeek(weekStart: string, weeks: number): string {
  return addDays(weekStart, 7 * weeks);
}
export function isCurrentWeek(weekStart: string, today: string): boolean {
  return today >= weekStart && today < shiftWeek(weekStart, 1);
}
