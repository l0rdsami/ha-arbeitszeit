import { html, nothing } from "lit";
import {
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
function figures(day: DayView, today: string): string {
  const credited = day.worked_h + day.einsatz_credit_h;
  const empty = !credited && (day.date > today || !day.target_h);
  return day.date !== today && empty ? "–" : formatHours(day.worked_h);
}
function notes(day: DayView, breaks: boolean): string[] {
  const found: string[] = [];
  if (day.absence) found.push(ABSENCE[day.absence] ?? day.absence);
  if (day.holiday) found.push(day.holiday);
  for (const b of day.blocks.filter((b) => b.date !== day.date))
    found.push(
      `${KIND[b.kind]} von ${weekdayName(b.date)}, ${b.start_time} Uhr`,
    );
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
  const sum = figures(day, week.today);
  const meta = notes(day, breaks);
  const compact =
    index >= 5 && !day.blocks.length && !meta.length && sum === "–";
  return html`<button
    type="button"
    class="day ${open ? "open" : ""} ${day.date === week.today ? "today" : ""} ${compact ? "compact" : ""}"
    data-day=${day.date}
    aria-expanded=${open}
    aria-current=${day.date === week.today ? "date" : nothing}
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
      ><strong>${sum}</strong>
      ${day.date === week.today ? html`<span class="meta">heute</span>` : nothing}
      ${
        day.einsatz_credit_h
          ? html`<span class="meta extra"
              >+ ${hoursUnit(day.einsatz_credit_h)}
              Einsatz${day.einsatz_estimated_h ? " geschätzt" : ""}</span
            >`
          : nothing
      }</span
    >
    ${meta.length ? html`<span class="notes">${meta.join(" · ")}</span>` : nothing}
  </button>`;
}
