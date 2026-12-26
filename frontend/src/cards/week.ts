import { css, html, nothing } from "lit";
import {
  formatDay,
  einsatzPart,
  formatHours,
  hoursUnit,
  weekLabel,
  weekdayIndex,
  weekdayShort,
} from "../logic/format";
import type { Figures, DayView, WeekData } from "../types";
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
    const worked = day.worked_h + (einsatz ? 0 : day.einsatz_credit_h);
    return html`<div class="bar">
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
        <div class="worked" data-worked style="height:${pct(worked)}"></div>
      </div>
    </div>`;
  }
  private _sum({ worked_h, credit_h, target_h }: Figures) {
    const sum = worked_h + credit_h;
    return target_h
      ? `${formatHours(sum)} von ${hoursUnit(target_h)}`
      : hoursUnit(sum);
  }
  private _einsatz({ credit_h, estimated_h }: Figures) {
    const part = einsatzPart(credit_h, estimated_h);
    return part
      ? html`<div class="meta" data-einsatz-part>${part}</div>`
      : nothing;
  }
  protected body(week: WeekData) {
    const einsatz = this._flag("show_einsatz");
    const credited = (d: DayView) => d.worked_h + d.einsatz_credit_h;
    const scale = Math.max(
      1,
      ...week.days.map((d) => Math.max(d.target_h, credited(d))),
    );
    return this._link(html`
      <div class="head">
        <span>${weekLabel(week.week_start, week.week_end)}</span>
        <span class="meta">${this._sum(week.totals)}</span>
      </div>
      ${this._einsatz(week.totals)}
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
