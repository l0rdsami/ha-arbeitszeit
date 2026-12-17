import { css, html, nothing } from "lit";
import { errorMessage } from "../logic/edit";
import { formatHours, weekdayName } from "../logic/format";
import type { Current, Running, Status } from "../types";
import { FormElement, errorBox } from "./form";

const SETTLE_MS = 1000;
const LIMIT_MS = 10000;

export interface BarLock {
  until: number;
  running?: boolean;
  awaiting?: boolean;
  tap?: object;
}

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
    lock: { attribute: false },
  };
  declare current: Current;
  declare reload: () => void;
  declare lock: BarLock;

  willUpdate(changed: Map<string, unknown>) {
    if (!changed.has("current")) return;
    const before = changed.get("current") as Current | undefined;
    const now = this.current;
    const switched = before && before.running?.id !== now.running?.id;
    if (this.lock.awaiting) {
      this.lock.awaiting = this.lock.running = false;
      this.lock.until = performance.now() + SETTLE_MS;
      return;
    }
    if (switched)
      this.lock.until = Math.max(
        this.lock.until,
        performance.now() + SETTLE_MS,
      );
    if (switched || (before && before.status !== now.status))
      this._error = undefined;
  }

  private _wait(change: Partial<BarLock>) {
    Object.assign(this.lock, change, { until: performance.now() + LIMIT_MS });
    setTimeout(() => this.requestUpdate(), LIMIT_MS);
    this.requestUpdate();
  }

  private async _tap(action: "start" | "stop", shown: string | null) {
    if (performance.now() < this.lock.until) return;
    const tap = {};
    this._wait({ tap, running: true, awaiting: false });
    this._error = undefined;
    let refusal: string | undefined;
    try {
      await this.hass!.callWS({
        type: "arbeitszeit/start_stop",
        action,
        shown,
      });
    } catch (err) {
      refusal = errorMessage(err, (key, values) =>
        this.hass!.localize(key, values),
      );
    }
    if (this.lock.tap !== tap) return;
    this._error = refusal;
    this._wait({ awaiting: true });
    this.reload();
  }

  private _held(e: KeyboardEvent) {
    if (e.repeat && (e.key === "Enter" || e.key === " ")) e.preventDefault();
  }

  private _since(running: Running) {
    const day = running.started_today ? "" : `${weekdayName(running.date)}, `;
    return `seit ${day}${running.start_time} · ${formatHours(running.worked_h)} h`;
  }

  private _button(running: Running | null) {
    const action = running ? "stop" : "start";
    return html`<button
      type="button"
      class=${running ? "" : "primary"}
      data-action=${action}
      aria-disabled=${!!this.lock.running && performance.now() < this.lock.until}
      @click=${() => this._tap(action, running?.id ?? null)}
      @keydown=${this._held}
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
  .status-bar button[aria-disabled="true"] {
    opacity: 0.5;
    cursor: default;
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
