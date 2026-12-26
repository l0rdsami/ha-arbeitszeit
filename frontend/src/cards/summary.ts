import { css, html, nothing } from "lit";
import { canOpen } from "../logic/open";
import "../view/status-bar";
import { barStyles } from "../view/status-bar";
import { einsatzLine, formatHours } from "../logic/format";
import type { Figures, SummaryData } from "../types";
import { ArbeitszeitCard, cardStyles } from "./base";
export class ArbeitszeitSummaryCard extends ArbeitszeitCard<SummaryData> {
  protected readonly defaultTitle = "Arbeitszeit";
  protected readonly opensPanel = true;
  protected readonly keepsData = true;
  protected message() {
    return { type: "arbeitszeit/summary" };
  }
  private _week(figures: Figures) {
    const part = einsatzLine(figures);
    return html`<div class="tile" data-tile="week">
      <small>Woche</small>
      <span
        ><strong>${formatHours(figures.worked_h)}</strong>&nbsp;h
        gearbeitet</span
      >
      ${part ? html`<span class="meta" data-einsatz-part>${part}</span>` : nothing}
    </div>`;
  }
  private _openLink() {
    return canOpen(this.hass!)
      ? this._link(html`<span class="meta">Arbeitszeit öffnen</span>`)
      : nothing;
  }
  protected body(data: SummaryData) {
    const week = this._flag("show_week");
    return html`<arbeitszeit-status-bar
        .hass=${this.hass}
        .current=${data}
        .reload=${this._reload}
        .lock=${this._barLock}
        .showToday=${this._flag("show_today")}
      ></arbeitszeit-status-bar>
      ${
        week
          ? this._link(html`<div class="tiles">${this._week(data.week)}</div>`)
          : this._openLink()
      }`;
  }
  static styles = [
    cardStyles,
    barStyles,
    css`
      arbeitszeit-status-bar {
        display: block;
        margin-bottom: 12px;
      }
      .tiles {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(110px, 1fr));
        gap: 8px;
      }
      .tile {
        display: flex;
        flex-direction: column;
        gap: 2px;
      }
      .tile small {
        color: var(--secondary-text-color);
      }
      .tile strong {
        font-size: 24px;
        font-weight: 500;
      }
      @container (max-width: 400px) {
        .tile strong {
          font-size: 20px;
        }
      }
    `,
  ];
}
