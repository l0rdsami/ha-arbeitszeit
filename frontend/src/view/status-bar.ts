import { css, html, nothing } from "lit";
import { formatHours, weekdayName } from "../logic/format";
import type { Current, Running, Status } from "../types";
import { FormElement, errorBox } from "./form";

const STATUS: Record<Status, string> = {
  inaktiv: "Inaktiv",
  arbeitet: "Arbeitet",
  weg: "Weg",
  nachfrage: "Nachfrage",
  einsatz: "Einsatz",
};

export class StatusBar extends FormElement {
  static properties = {
    ...FormElement.properties,
    current: { attribute: false },
    reload: { attribute: false },
    _busy: { state: true },
  };
  declare current: Current;
  declare reload: () => Promise<void>;
  declare private _busy: boolean;

  constructor() {
    super();
    this._busy = false;
  }

  private async _tap(service: "start" | "stop") {
    if (this._busy) return;
    this._busy = true;
    await this.send(() => this.service(service, {}));
    await this.reload();
    this._busy = false;
  }

  private _since(running: Running) {
    const day = running.started_today ? "" : `${weekdayName(running.date)}, `;
    return `seit ${day}${running.start_time} · ${formatHours(running.worked_h)} h`;
  }

  private _button(running: Running | null) {
    const service = running ? "stop" : "start";
    return html`<button
      type="button"
      class=${running ? "" : "primary"}
      data-action=${service}
      aria-disabled=${this._busy}
      @click=${() => this._tap(service)}
    >
      ${running ? "Stoppen" : "Starten"}
    </button>`;
  }

  render() {
    const { status, running } = this.current;
    return html`<div class="status-bar">
      <span class="dot ${status}" aria-hidden="true"></span>
      <span class="what"
        ><strong role="status" data-status>${STATUS[status]}</strong>
        ${running ? html`<span class="meta">${this._since(running)}</span>` : nothing}</span
      >
      ${status === "einsatz" ? nothing : this._button(running)}
      ${errorBox(this._error)}
    </div>`;
  }
}

export const barStyles = css`
  .status-bar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 10px;
  }
  .status-bar strong {
    font-weight: 500;
  }
  .status-bar button {
    margin-left: auto;
    min-width: 112px;
    min-height: 44px;
  }
  .status-bar .error {
    flex-basis: 100%;
    margin: 0;
  }
  .dot {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: var(--divider-color);
  }
  .dot.arbeitet {
    background: var(--success-color, #43a047);
  }
  .dot.weg,
  .dot.nachfrage,
  .dot.einsatz {
    background: var(--warning-color, #ff9800);
  }
`;

if (!customElements.get("arbeitszeit-status-bar"))
  customElements.define("arbeitszeit-status-bar", StatusBar);
