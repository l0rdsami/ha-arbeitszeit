import { html, nothing } from "lit";
import {
  formatDelta,
  formatHours,
  weekdayIndex,
  weekdayShort,
} from "../logic/format";
import {
  breakSpan,
  percent,
  place,
  sessionSpan,
  type Span,
} from "../logic/timeline";
import type { DayView, SessionView, WeekData } from "../types";
import { ABSENCE, KIND } from "./labels";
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
  const excluded = day.absence === "buerotag";
  return [
    formatHours(credited),
    excluded ? "" : formatDelta(credited - day.target_h),
  ];
}
function notes(day: DayView): string[] {
  const found: string[] = [];
  if (day.absence) found.push(ABSENCE[day.absence] ?? day.absence);
  if (day.booked_h !== null) {
    const diff = day.diff_h === null ? "" : ` (${formatDelta(day.diff_h)})`;
    found.push(`Gebucht ${formatHours(day.booked_h)}${diff}`);
  }
  if (day.sessions.some(missingCreditDay)) found.push("Anrechnungstag fehlt");
  if (day.sessions.some((s) => !s.confirmed)) found.push("Einsatz unbestätigt");
  return found;
}
function track(day: DayView, week: WeekData, axis: Span, breaks: boolean) {
  const sessions = [...day.sessions].sort((a, b) =>
    a.kind === b.kind ? 0 : a.kind === "work" ? -1 : 1,
  );
  return html`<span class="track" aria-hidden="true">
    ${sessions.map((s) => {
      const span = sessionSpan(s, week.today, week.now);
      const gaps = breaks
        ? s.breaks.filter((b) => b.status === "deducted")
        : [];
      return html`<span
          class="block ${s.kind} ${s.confirmed ? "" : "unconfirmed"}"
          data-block=${s.id}
          style=${place(span, axis)}
        ></span
        >${gaps.map(
          (b) =>
            html`<span
              class="gap"
              data-gap=${b.id}
              style=${place(breakSpan(span, b), axis)}
            ></span>`,
        )}`;
    })}
    ${
      axis.to > 1440
        ? html`<span
            class="midnight"
            data-midnight
            style="left:${percent(1440, axis).toFixed(2)}%"
          ></span>`
        : nothing
    }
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
  const meta = notes(day);
  const compact =
    index >= 5 && !day.sessions.length && !meta.length && sum === "–";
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
    ${compact ? html`<span></span>` : track(day, week, axis, breaks)}
    <span class="sr">
      ${day.sessions.map(
        (s) => `${KIND[s.kind]} ${s.start_time} bis ${s.end_time ?? "jetzt"}, `,
      )}
    </span>
    <span class="figures"
      ><strong>${sum}</strong> <span class="meta">${diff}</span></span
    >
    ${meta.length ? html`<span class="notes">${meta.join(" · ")}</span>` : nothing}
  </button>`;
}
