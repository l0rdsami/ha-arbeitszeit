import { html, nothing } from "lit";
import {
  formatDelta,
  formatHours,
  hoursUnit,
  weekdayIndex,
  weekdayName,
  weekdayShort,
} from "../logic/format";
import { clock, place, type Span } from "../logic/timeline";
import type { DayView, SessionView, WeekData } from "../types";
import { ABSENCE, KIND } from "./labels";
export const openBreak = (s: SessionView) =>
  s.breaks.some((b) => b.status === "pending");
const missingCreditDay = (s: SessionView) =>
  s.crosses_cutoff &&
  s.confirmed &&
  !s.no_credit &&
  !s.too_long &&
  s.credit_date === null;
function figures(day: DayView, today: string): [string, string] {
  const credited = day.worked_h + day.einsatz_credit_h;
  if (day.date === today) return [formatHours(credited), "heute"];
  if (!credited && (day.date > today || !day.target_h)) return ["–", ""];
  return [
    formatHours(credited),
    excluded(day) ? "" : formatDelta(credited - day.target_h),
  ];
}
const excluded = (day: DayView) =>
  day.absence === "buerotag" && day.office_h === null;
const counting = (day: DayView) => !day.absence || day.office_h !== null;
function absenceLabel(day: DayView): string {
  if (day.absence !== "buerotag") return ABSENCE[day.absence!] ?? day.absence!;
  return day.office_h === null
    ? "Bürotag, zählt nicht: Bürozeit fehlt"
    : `Bürotag · Büro ${formatHours(day.office_h)}`;
}
function left(day: DayView): number {
  return counting(day) ? day.target_h - day.worked_h - day.einsatz_credit_h : 0;
}
function notes(day: DayView, week: WeekData, breaks: boolean): string[] {
  const found: string[] = [];
  const crediting = week.crediting;
  if (day.absence) found.push(absenceLabel(day));
  if (day.holiday) found.push(day.holiday);
  for (const c of day.corrections)
    found.push(
      `Korrektur ${formatDelta(c.hours)}${c.reason ? ` · ${c.reason}` : ""}`,
    );
  if (day.date === week.today && Math.round(left(day) * 60) > 0)
    found.push(`noch ${hoursUnit(left(day))}`);
  if (day.booked_h !== null) {
    const diff = day.diff_h === null ? "" : ` (${formatDelta(day.diff_h)})`;
    found.push(`Gebucht ${formatHours(day.booked_h)}${diff}`);
  }
  for (const b of day.blocks.filter((b) => b.date !== day.date))
    found.push(
      `${KIND[b.kind]} von ${weekdayName(b.date)}, ${b.start_time} Uhr`,
    );
  if (crediting && day.sessions.some(missingCreditDay))
    found.push("Anrechnungstag fehlt");
  if (day.sessions.some((s) => !s.confirmed)) found.push("Einsatz unbestätigt");
  if (breaks && day.sessions.some(openBreak)) found.push("Pause offen");
  return found;
}
function track(day: DayView, axis: Span, breaks: boolean) {
  const blocks = [...day.blocks].sort((a, b) =>
    a.kind === b.kind ? 0 : a.kind === "work" ? -1 : 1,
  );
  return html`<span class="track" aria-hidden="true">
    ${blocks.map(
      (block) =>
        html`<span
            class="block ${block.kind} ${block.confirmed ? "" : "unconfirmed"}"
            data-block=${block.session_id}
            style=${place(block, axis)}
          ></span
          >${(breaks ? block.gaps : []).map(
            (gap) =>
              html`<span
                class="gap"
                data-gap=${gap.break_id}
                style=${place(gap, axis)}
              ></span>`,
          )}`,
    )}
  </span>`;
}
export function dayRow(
  day: DayView,
  week: WeekData,
  axis: Span,
  open: boolean,
  breaks: boolean,
  toggle: () => void,
) {
  const index = weekdayIndex(day.date);
  const [sum, diff] = figures(day, week.today);
  const meta = notes(day, week, breaks);
  const compact =
    index >= 5 && !day.blocks.length && !meta.length && sum === "–";
  return html`<button
    type="button"
    class="day ${open ? "open" : ""} ${day.date === week.today ? "today" : ""} ${compact ? "compact" : ""}"
    data-day=${day.date}
    aria-expanded=${open}
    @click=${toggle}
  >
    <span class="name"
      >${weekdayShort(index)} ${Number(day.date.slice(8))}.</span
    >
    ${compact ? html`<span></span>` : track(day, axis, breaks)}
    <span class="sr">
      ${day.blocks.map(
        (b) => `${KIND[b.kind]} ${clock(b.from)} bis ${clock(b.to)}, `,
      )}
    </span>
    <span class="figures"
      ><strong>${sum}</strong> <span class="meta">${diff}</span></span
    >
    ${meta.length ? html`<span class="notes">${meta.join(" · ")}</span>` : nothing}
  </button>`;
}
