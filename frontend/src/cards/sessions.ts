import { html } from "lit";
import { formatDay, weekdayIndex, weekdayShort } from "../logic/format";
import type { WeekData } from "../types";
import { cardStyles } from "./base";
import { ArbeitszeitWeekCard, weekStyles } from "./week-card";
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
  static styles = [cardStyles, weekStyles];
}
