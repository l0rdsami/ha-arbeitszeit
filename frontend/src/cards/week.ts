import { css, html, nothing } from "lit";
import {
  formatDay,
  formatHours,
  weekLabel,
  weekdayIndex,
  weekdayShort,
} from "../logic/format";
import type { DayView, WeekData } from "../types";
import { ArbeitszeitCard, cardStyles } from "./base";
export class ArbeitszeitWeekCard extends ArbeitszeitCard<WeekData> {
  protected readonly defaultTitle = "Woche";
  protected readonly opensPanel = true;
  protected message() {
    return { type: "arbeitszeit/week" };
  }
  private _bar(day: DayView, scale: number) {
    const pct = (hours: number) => `${Math.round((hours / scale) * 100)}%`;
    const einsatz = this._flag("show_einsatz");
    return html`<div class="bar">
      <div class="target" data-target style="bottom:${pct(day.target_h)}"></div>
      <div class="stack">
        ${
          einsatz && day.einsatz_credit_h > 0
            ? html`<div
                class="einsatz"
                data-einsatz
                style="height:${pct(day.einsatz_credit_h)}"
              ></div>`
            : nothing
        }
        <div
          class="worked"
          data-worked
          style="height:${pct(day.worked_h)}"
        ></div>
      </div>
    </div>`;
  }
  protected body(week: WeekData) {
    const einsatz = this._flag("show_einsatz");
    const credited = (d: DayView) =>
      d.worked_h + (einsatz ? d.einsatz_credit_h : 0);
    const scale = Math.max(
      1,
      ...week.days.map((d) => Math.max(d.target_h, credited(d))),
    );
    return this._link(html`
      <div class="head">
        <span>${weekLabel(week.week_start, week.week_end)}</span>
        <span class="meta"
          >Ist
          ${formatHours(week.totals.worked_h + (einsatz ? week.totals.credit_h : 0))}
          · Soll ${formatHours(week.totals.target_h)}</span
        >
      </div>
      <div class="days">
        ${week.days.map(
          (d) =>
            html`<div
              class="day ${d.date === week.today ? "today" : ""}"
              data-day=${d.date}
            >
              ${this._bar(d, scale)}
              <strong>${formatHours(credited(d))}</strong>
              ${
                einsatz && d.einsatz_credit_h > 0
                  ? html`<small class="einsatz-text"
                      >+${formatHours(d.einsatz_credit_h)} Einsatz</small
                    >`
                  : nothing
              }
              <small
                >${weekdayShort(weekdayIndex(d.date))}
                ${formatDay(d.date)}</small
              >
            </div>`,
        )}
      </div>
    `);
  }
  static styles = [
    cardStyles,
    css`
      .head {
        display: flex;
        flex-wrap: wrap;
        justify-content: space-between;
        gap: 4px;
        margin-bottom: 8px;
      }
      .days {
        display: grid;
        grid-template-columns: repeat(7, minmax(0, 1fr));
        gap: 6px;
      }
      .day {
        display: flex;
        flex-direction: column;
        align-items: center;
        gap: 2px;
        text-align: center;
        font-size: 13px;
        border-radius: 8px;
      }
      .day.today {
        outline: 2px solid var(--primary-color);
      }
      .bar {
        position: relative;
        width: 100%;
        height: 100px;
        border-radius: 6px;
        background: var(--divider-color);
        overflow: hidden;
      }
      .stack {
        position: absolute;
        inset: 0;
        display: flex;
        flex-direction: column-reverse;
      }
      .worked {
        background: var(--primary-color);
      }
      .einsatz {
        background: var(--warning-color, #ff9800);
      }
      .target {
        position: absolute;
        left: 0;
        right: 0;
        border-top: 2px dashed var(--primary-text-color);
        z-index: 1;
      }
      small {
        color: var(--secondary-text-color);
        font-size: 11px;
      }
      @container (max-width: 400px) {
        .bar {
          height: 80px;
        }
        .einsatz-text {
          display: none;
        }
      }
    `,
  ];
}
