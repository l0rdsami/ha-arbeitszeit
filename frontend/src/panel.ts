import { css, html, nothing } from "lit";
import { formatDay } from "./logic/format";
import type { PendingBreak, WeekData } from "./types";
import { button } from "./view/form";
import "./view/status-bar";
import { barStyles } from "./view/status-bar";
import { ArbeitszeitView } from "./view/week-view";
export class ArbeitszeitPanel extends ArbeitszeitView {
  static properties = {
    ...ArbeitszeitView.properties,
    narrow: { type: Boolean, reflect: true },
  };
  declare narrow: boolean;
  protected readonly defaultTitle = "Arbeitszeit";
  constructor() {
    super();
    this.narrow = false;
    this._config = { type: "panel" };
  }
  protected body(): never {
    throw new Error("the panel renders itself");
  }
  private _answer(brk: PendingBreak, deduct: boolean) {
    return this._act(() =>
      this.hass!.callWS({
        type: "arbeitszeit/answer_break",
        break_id: brk.id,
        deduct,
      }),
    );
  }
  private _renderQuestions(week: WeekData) {
    if (!week.pending_breaks.length) return nothing;
    return html`<section class="box questions az">
      <h2>Offene Fragen</h2>
      ${week.pending_breaks.map(
        (b) =>
          html`<div class="line" data-break=${b.id}>
            <span
              >Pause ${formatDay(b.date)} ${b.start_time}–${b.end_time}
              abziehen?</span
            >
            <span class="actions end">
              ${button("deduct", "Ja, abziehen", () => this._answer(b, true), "primary")}
              ${button("keep", "Nein, war Arbeit", () => this._answer(b, false))}
            </span>
          </div>`,
      )}
    </section>`;
  }
  render() {
    const week = this._data;
    return html`
      <div class="topbar">
        <ha-menu-button
          .hass=${this.hass}
          .narrow=${this.narrow}
        ></ha-menu-button>
        <h1>Arbeitszeit</h1>
      </div>
      <main>
        ${this._renderError(this._error)}
        ${this._renderError(this._actionError)}
        ${
          week
            ? html`<section class="box current">
                  <arbeitszeit-status-bar
                    .hass=${this.hass}
                    .current=${week}
                    .reload=${this._reload}
                    .lock=${this._barLock}
                  ></arbeitszeit-status-bar>
                </section>
                ${this._renderQuestions(week)}
                <section class="box">${this.view(week)}</section>`
            : this._error
              ? nothing
              : html`<p class="meta">Lädt …</p>`
        }
      </main>
    `;
  }
  static styles = [
    ...ArbeitszeitView.styles,
    barStyles,
    css`
      :host {
        min-height: 100%;
        background: var(--primary-background-color);
        font-family: var(--paper-font-body1_-_font-family, Roboto, sans-serif);
      }
      .topbar {
        display: flex;
        align-items: center;
        gap: 8px;
        height: 56px;
        padding: 0 12px;
        background: var(--app-header-background-color, var(--primary-color));
        color: var(--app-header-text-color, #fff);
      }
      h1 {
        font-size: 20px;
        font-weight: 400;
        margin: 0;
      }
      h2 {
        font-size: 16px;
        margin: 0 0 8px;
      }
      main {
        max-width: 760px;
        margin: 0 auto;
        padding: 16px;
        box-sizing: border-box;
      }
      :host([narrow]) main {
        padding: 8px;
      }
      .box {
        background: var(--card-background-color, #fff);
        border-radius: var(--ha-card-border-radius, 12px);
        box-shadow: var(--ha-card-box-shadow, 0 1px 3px rgba(0, 0, 0, 0.2));
        padding: 8px 0 0;
        margin-bottom: 12px;
        overflow: hidden;
      }
      .current,
      .questions {
        padding: 12px;
      }
    `,
  ];
}
