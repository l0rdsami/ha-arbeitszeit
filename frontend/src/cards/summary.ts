import { css, html, nothing } from "lit";
import { canOpen } from "../logic/open";
import "../view/status-bar";
import { barStyles } from "../view/status-bar";
import { formatDelta, formatHours } from "../logic/format";
import type { Figures, SummaryData } from "../types";
import { ArbeitszeitCard, cardStyles } from "./base";
export class ArbeitszeitSummaryCard extends ArbeitszeitCard<SummaryData> {
  protected readonly defaultTitle = "Arbeitszeit";
  protected readonly opensPanel = true;
  protected readonly keepsData = true;
  protected message() {
    return { type: "arbeitszeit/summary" };
  }
  private _period(name: string, label: string, f: Figures) {
    const credited = f.worked_h + f.credit_h;
    return html`<div class="tile" data-tile=${name}>
      <small>${label}</small>
      <strong>${formatHours(credited)}</strong>
      <span class="meta"
        >Soll ${formatHours(f.target_h)} · ${formatDelta(f.delta_h)}</span
      >
    </div>`;
  }
  private _openLink() {
    return canOpen(this.hass!)
      ? this._link(html`<span class="meta">Arbeitszeit öffnen</span>`)
      : nothing;
  }
  protected body(data: SummaryData) {
    const tiles = html`
      <div class="tiles">
        ${this._flag("show_today") ? this._period("today", "Heute", data.today) : nothing}
        ${this._flag("show_week") ? this._period("week", "Woche", data.week) : nothing}
        ${
          this._flag("show_balance")
            ? html`<div class="tile" data-tile="balance">
                <small>Saldo</small>
                <strong>${formatDelta(data.balance_h)}</strong>
                <span class="meta"
                  >inkl. heute ${formatDelta(data.balance_incl_today_h)}</span
                >
              </div>`
            : nothing
        }
      </div>
    `;
    return html`<arbeitszeit-status-bar
        .hass=${this.hass}
        .current=${data}
        .reload=${this._reload}
        .lock=${this._barLock}
      ></arbeitszeit-status-bar>
      ${
        this._flag("show_today") ||
        this._flag("show_week") ||
        this._flag("show_balance")
          ? this._link(tiles)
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
