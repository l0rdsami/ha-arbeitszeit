import { css, html, nothing } from "lit";
import type { WeekData } from "../types";
import { cardStyles } from "./base";
import { ArbeitszeitWeekCard } from "./week-card";
export class ArbeitszeitReviewsCard extends ArbeitszeitWeekCard {
  protected readonly defaultTitle = "Offene Fragen";
  private _hidden() {
    const empty =
      !!this._data &&
      !this._error &&
      !this._data.open_reviews.length &&
      !this._data.pending_breaks.length;
    return empty && this._flag("hide_when_empty", false);
  }
  render() {
    return this._hidden() ? nothing : super.render();
  }
  updated() {
    this.toggleAttribute("hidden", this._hidden());
  }
  protected busy() {
    return !!this._correcting;
  }
  protected body(week: WeekData) {
    if (!week.open_reviews.length && !week.pending_breaks.length)
      return html`<p class="meta">Keine offenen Fragen.</p>`;
    return this._questions(week);
  }
  static styles = [
    cardStyles,
    css`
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
      .question {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 8px;
        padding: 6px 0;
      }
    `,
  ];
}
