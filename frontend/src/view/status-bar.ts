import { defineElement } from "../boot";
import { css, html, nothing } from "lit";
import {
  formatDelta,
  formatHours,
  hoursUnit,
  weekdayName,
} from "../logic/format";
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

const PAUSED =
  "startet erst wieder automatisch, wenn du den Schreibtisch kurz verlässt";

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
    showToday: { attribute: false },
  };
  declare showToday?: boolean;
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

  private async _tap(action: "start" | "stop") {
    if (performance.now() < this.lock.until) return;
    const shown = this.current.token;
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
      refusal = this.refusal(err);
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
      @click=${() => this._tap(action)}
      @keydown=${this._held}
    >
      ${running ? "Stoppen" : "Starten"}
    </button>`;
  }

  private _label() {
    const { status, running, away_since, paused } = this.current;
    if (away_since && (status === "weg" || status === "nachfrage"))
      return `Weg seit ${away_since}`;
    return paused && status === "inaktiv" && !running
      ? `${STATUS.inaktiv} · ${PAUSED}`
      : STATUS[status];
  }

  private _today() {
    const figures = this.current.today_figures;
    if (!figures || this.showToday === false) return nothing;
    const { counted_h: counted, target_h: target, counting } = figures;
    if (!counted && !target) return nothing;
    const left = Math.round((target - counted) * 60);
    const rest = !counting
      ? ""
      : left > 0
        ? ` · noch ${hoursUnit(left / 60)}`
        : ` · ${formatDelta(-left / 60)}\u00a0h`;
    return html`<span class="today" data-today
      >Heute ${hoursUnit(counted)}${rest}</span
    >`;
  }

  render() {
    const { status, running } = this.current;
    return html`<div class="status-bar">
      <span class="dot ${status}" aria-hidden="true"></span>
      <span class="what"
        ><strong role="status" data-status tabindex="-1"
          >${this._label()}</strong
        >
        ${running ? html`<span class="meta">${this._since(running)}</span>` : nothing}</span
      >
      ${status === "einsatz" ? nothing : this._button(running)} ${this._today()}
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
  .status-bar .today {
    flex-basis: 100%;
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

defineElement("arbeitszeit-status-bar", StatusBar);
