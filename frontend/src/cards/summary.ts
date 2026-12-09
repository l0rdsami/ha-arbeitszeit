import { css, html, nothing } from "lit";
import { formatDelta, formatHours } from "../logic/format";
import type { Figures, SummaryData } from "../types";
import { ArbeitszeitCard, cardStyles } from "./base";

const STATUS: Record<SummaryData["status"], string> = {
  inaktiv: "Inaktiv",
  arbeitet: "Arbeitet",
  weg: "Weg",
  nachfrage: "Nachfrage",
  einsatz: "Einsatz",
};

export class ArbeitszeitSummaryCard extends ArbeitszeitCard<SummaryData> {
  protected readonly defaultTitle = "Arbeitszeit";
  protected message() {
    return { type: "arbeitszeit/summary" };
  }

  private _period(name: string, label: string, f: Figures) {
    const credited = f.worked_h + f.credit_h;
    return html`<div class="tile" data-tile=${name}>
      <small>${label}</small>
      <strong>${formatHours(credited)}</strong>
      <span class="meta"
        >Soll ${formatHours(f.target_h)} ·
        ${formatDelta(credited - f.target_h)}</span
      >
    </div>`;
  }

  protected body(data: SummaryData) {
    return html`
      <div class="status" data-status>${STATUS[data.status]}</div>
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
  }

  static styles = [
    cardStyles,
    css`
      .status {
        font-size: 13px;
        color: var(--secondary-text-color);
        margin-bottom: 8px;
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
