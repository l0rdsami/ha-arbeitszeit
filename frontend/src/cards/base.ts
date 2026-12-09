import {
  LitElement,
  css,
  html,
  nothing,
  type CSSResultGroup,
  type TemplateResult,
} from "lit";
import { errorMessage } from "../logic/edit";
import type { Hass } from "../types";

export interface CardConfig {
  type: string;
  title?: string;
  [key: string]: unknown;
}

const REFRESH_MS = 60_000;

export const cardStyles = css`
  :host {
    display: block;
    container-type: inline-size;
    color: var(--primary-text-color);
  }
  :host([hidden]) {
    display: none;
  }
  .card {
    background: var(--ha-card-background, var(--card-background-color, #fff));
    border-radius: var(--ha-card-border-radius, 12px);
    box-shadow: var(--ha-card-box-shadow, none);
    border: var(--ha-card-border-width, 1px) solid
      var(--ha-card-border-color, var(--divider-color));
    padding: 12px 16px 16px;
    box-sizing: border-box;
  }
  .title {
    font-size: 16px;
    font-weight: 500;
    margin: 0 0 8px;
  }
  .meta {
    color: var(--secondary-text-color);
    font-size: 13px;
  }
  .error,
  .unavailable {
    border-radius: 8px;
    padding: 8px 12px;
    margin: 8px 0;
  }
  .error {
    background: var(--error-color, #db4437);
    color: #fff;
  }
  .unavailable {
    background: var(--secondary-background-color);
    color: var(--secondary-text-color);
  }
  .buttons {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-left: auto;
  }
  button {
    font: inherit;
    min-height: 40px;
    padding: 0 14px;
    border-radius: 20px;
    border: 1px solid var(--divider-color);
    background: var(--card-background-color, #fff);
    color: var(--primary-text-color);
    cursor: pointer;
  }
  button.primary {
    background: var(--primary-color);
    border-color: var(--primary-color);
    color: var(--text-primary-color, #fff);
  }
  button.danger {
    background: var(--error-color, #db4437);
    border-color: var(--error-color, #db4437);
    color: #fff;
  }
  input {
    font: inherit;
    padding: 8px;
    border: 1px solid var(--divider-color);
    border-radius: 8px;
    background: var(--card-background-color, #fff);
    color: var(--primary-text-color);
  }
  @container (max-width: 400px) {
    .card {
      padding: 8px 10px 12px;
    }
    .buttons {
      width: 100%;
      margin-left: 0;
    }
    .buttons button {
      flex: 1;
    }
  }
`;

/**
 * What every card shares: the config, a periodic load through one websocket
 * command, and the "not available" message instead of a crash when the
 * integration is not loaded (or hass has not arrived yet).
 */
export abstract class ArbeitszeitCard<Data> extends LitElement {
  static properties = {
    hass: { attribute: false },
    _config: { state: true },
    _data: { state: true },
    _error: { state: true },
    _actionError: { state: true },
  };

  declare hass?: Hass;
  declare protected _config?: CardConfig;
  declare protected _data?: Data;
  declare protected _error?: string;
  declare protected _actionError?: string;
  private _unsubscribe?: () => void;
  private _subscribing = false;
  private _timer?: ReturnType<typeof setInterval>;
  private _started = false;

  protected abstract readonly defaultTitle: string;
  protected abstract message(): Record<string, unknown>;
  protected abstract body(data: Data): TemplateResult | typeof nothing;
  /** Holds off the periodic refresh (an edit is open). */
  protected busy(): boolean {
    return false;
  }

  setConfig(config: CardConfig) {
    this._config = { ...config };
    this._started = false;
    this._load();
  }

  getCardSize() {
    return 3;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 4 };
  }

  connectedCallback() {
    super.connectedCallback();
    this._timer = setInterval(() => {
      if (!this.busy()) void this._load();
    }, REFRESH_MS);
    void this._subscribe();
  }

  disconnectedCallback() {
    super.disconnectedCallback();
    clearInterval(this._timer);
    this._unsubscribe?.();
    this._unsubscribe = undefined;
  }

  /** Reload as soon as the integration reports a change; the timer is the fallback. */
  private async _subscribe() {
    const hass = this.hass;
    if (!hass?.connection || this._unsubscribe || this._subscribing) return;
    this._subscribing = true;
    try {
      const stop = await hass.connection.subscribeMessage(
        () => {
          if (!this.busy()) void this._load();
        },
        { type: "arbeitszeit/subscribe" },
      );
      if (this.isConnected) this._unsubscribe = stop;
      else stop();
    } catch {
      // the timer still refreshes
    } finally {
      this._subscribing = false;
    }
  }

  willUpdate(changed: Map<string, unknown>) {
    if (changed.has("hass") && this.hass) {
      void this._subscribe();
      if (!this._started) void this._load();
    }
  }

  protected async _load() {
    if (!this.hass || !this._config) return;
    if (!this._started) {
      try {
        await this.hass.loadBackendTranslation("exceptions", "arbeitszeit");
      } catch {
        // the texts are a nicety: the message of the error is the fallback
      }
    }
    this._started = true;
    try {
      this._data = await this.hass.callWS<Data>(this.message());
      this._error = undefined;
    } catch (err) {
      this._error = errorMessage(err);
    }
  }

  /** The German text of a failed call. */
  protected _errorText(err: unknown): string {
    return errorMessage(err, (key, values) => this.hass!.localize(key, values));
  }

  /** Run a change; an error stays on screen, success reloads the data. */
  protected async _act(call: () => Promise<unknown>): Promise<boolean> {
    this._actionError = undefined;
    try {
      await call();
    } catch (err) {
      this._actionError = this._errorText(err);
      return false;
    }
    await this._load();
    return true;
  }

  protected _service(service: string, data: Record<string, unknown>) {
    return this.hass!.callService("arbeitszeit", service, data);
  }

  protected _flag(name: string, fallback = true): boolean {
    const value = this._config?.[name];
    return typeof value === "boolean" ? value : fallback;
  }

  protected _renderError(message?: string) {
    return message
      ? html`<div class="error" data-error role="alert">${message}</div>`
      : nothing;
  }

  render(): TemplateResult | typeof nothing {
    const title = this._config?.title ?? this.defaultTitle;
    let content;
    if (this._error) {
      content = html`<div class="unavailable" data-unavailable>
        ${this._error}
      </div>`;
    } else if (!this.hass) {
      content = html`<div class="unavailable" data-unavailable>
        Warte auf Home Assistant …
      </div>`;
    } else if (!this._data) {
      content = html`<p class="meta">Lädt …</p>`;
    } else {
      content = html`${this._renderError(this._actionError)}${this.body(this._data)}`;
    }
    return html`<div class="card">
      ${title ? html`<h2 class="title">${title}</h2>` : nothing}${content}
    </div>`;
  }

  static styles: CSSResultGroup = cardStyles;
}
