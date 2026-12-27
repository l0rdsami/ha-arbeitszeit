import { property, state } from "lit/decorators.js";
import { LitElement, css } from "lit";
import { errorMessage } from "../logic/edit";
import type { Hass } from "../types";
const REFRESH_MS = 60000;
export const pageStyles = css`
  :host {
    display: block;
    container-type: inline-size;
    color: var(--primary-text-color);
  }
  :host([hidden]) {
    display: none;
  }
  .meta {
    color: var(--secondary-text-color);
    font-size: 13px;
  }
  .error {
    border-radius: 8px;
    padding: 8px 12px;
    margin: 8px 0;
    background: var(--error-color, #db4437);
    color: #fff;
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
`;
export abstract class ArbeitszeitPage<Data> extends LitElement {
  @property({ attribute: false }) hass?: Hass;
  @state() protected _data?: Data;
  @state() protected _error?: string;
  @state() protected _actionError?: string;
  private _unsubscribe?: () => void;
  private _subscribing = false;
  private _timer?: ReturnType<typeof setInterval>;
  private _started = false;
  private _request = 0;
  protected abstract message(): Record<string, unknown>;
  protected accepts(_data: Data): boolean {
    return true;
  }
  protected failed() {}
  connectedCallback() {
    super.connectedCallback();
    this._timer = setInterval(this._reload, REFRESH_MS);
    void this._subscribe();
  }
  disconnectedCallback() {
    super.disconnectedCallback();
    clearInterval(this._timer);
    this._unsubscribe?.();
    this._unsubscribe = undefined;
  }
  private async _subscribe() {
    const hass = this.hass;
    if (!hass?.connection || this._unsubscribe || this._subscribing) return;
    this._subscribing = true;
    try {
      const stop = await hass.connection.subscribeMessage(this._reload, {
        type: "arbeitszeit/subscribe",
      });
      if (this.isConnected) this._unsubscribe = stop;
      else stop();
    } catch {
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
    if (!this.hass) return;
    if (!this._started) {
      try {
        await this.hass.loadBackendTranslation("exceptions", "arbeitszeit");
      } catch {}
    }
    this._started = true;
    const request = ++this._request;
    try {
      const data = await this.hass.callWS<Data>(this.message());
      if (request !== this._request) return;
      if (!this.accepts(data)) return;
      this._data = data;
      this._error = undefined;
    } catch (err) {
      if (request !== this._request) return;
      this.failed();
      this._error = errorMessage(err);
    }
  }

  protected _reload = () => {
    void this._load();
  };

  protected async _focus(...selectors: string[]) {
    await this.updateComplete;
    const found = selectors.map((s) =>
      this.renderRoot.querySelector<HTMLElement>(s),
    );
    found.find(Boolean)?.focus();
  }
  protected async _act(call: () => Promise<unknown>) {
    this._actionError = undefined;
    try {
      await call();
    } catch (err) {
      this._actionError = errorMessage(err, (key, values) =>
        this.hass!.localize(key, values),
      );
      return;
    }
    await this._load();
  }
}
