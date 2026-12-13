import { css, html } from "lit";
import { formatDay, weekdayIndex, weekdayShort } from "../logic/format";
import type { WeekData } from "../types";
import { cardStyles } from "./base";
import { ArbeitszeitWeekCard } from "./week-card";
export class ArbeitszeitSessionsCard extends ArbeitszeitWeekCard {
  protected readonly defaultTitle = "Sitzungen";
  protected body(week: WeekData) {
    const days = week.days.filter((d) => d.sessions.length);
    return html`
      ${this._weekNav(week)}
      ${
        days.length
          ? days.map(
              (d) =>
                html`<section data-day=${d.date}>
                  <strong
                    >${weekdayShort(weekdayIndex(d.date))}
                    ${formatDay(d.date)}</strong
                  >
                  <ul>
                    ${d.sessions.map((s) => this._session(s, this._flag("show_breaks")))}
                  </ul>
                </section>`,
            )
          : html`<p class="meta">Keine Sitzungen in dieser Woche.</p>`
      }
    `;
  }
  static styles = [
    cardStyles,
    css`
      .weeknav {
        display: flex;
        align-items: center;
        gap: 8px;
        margin-bottom: 8px;
      }
      .weeknav .label {
        flex: 1;
        text-align: center;
        font-weight: 500;
      }
      ul {
        list-style: none;
        margin: 4px 0 8px;
        padding: 0;
      }
      .session {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 8px;
        padding: 6px 0;
        border-top: 1px solid var(--divider-color);
      }
      .session.editing {
        flex-direction: column;
        align-items: stretch;
      }
      .times {
        font-variant-numeric: tabular-nums;
        font-weight: 500;
      }
      .kind.einsatz {
        color: var(--warning-color, #ff9800);
      }
      .fields {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
      }
      .fields label {
        display: flex;
        flex-direction: column;
        font-size: 12px;
        color: var(--secondary-text-color);
      }
    `,
  ];
}
