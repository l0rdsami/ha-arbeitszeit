/** The Monday `weeks` weeks after `weekStart` (calendar days, no clock change). */
export function shiftWeek(weekStart: string, weeks: number): string {
  const [y, m, d] = weekStart.split("-").map(Number);
  const moved = new Date(Date.UTC(y, m - 1, d + 7 * weeks));
  return moved.toISOString().slice(0, 10);
}

export function isCurrentWeek(weekStart: string, today: string): boolean {
  return today >= weekStart && today < shiftWeek(weekStart, 1);
}
