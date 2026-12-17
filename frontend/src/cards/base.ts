import {
  LitElement,
  css,
  html,
  nothing,
  type CSSResultGroup,
  type TemplateResult,
} from "lit";
import { errorMessage } from "../logic/edit";
import { canOpen, openPanel } from "../logic/open";
import type { Hass } from "../types";
export interface CardConfig {
  type: string;
  title?: string;
  [key: string]: unknown;
}
const REFRESH_MS = 60000;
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
  .card.linked {
    cursor: pointer;
  }
  a.open {
    display: block;
    color: inherit;
    text-decoration: none;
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
  private _request = 0;
  private _latest?: Promise<void>;
  protected abstract readonly defaultTitle: string;
  protected readonly keepsData: boolean = false;
  protected abstract message(): Record<string, unknown>;
  protected accepts(_data: Data): boolean {
    return true;
  }
  protected failed() {}
  protected readonly opensPanel: boolean = false;
  protected abstract body(data: Data): TemplateResult | typeof nothing;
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
    this._timer = setInterval(this._refresh, REFRESH_MS);
    void this._subscribe();
  }
  disconnectedCallback() {
    super.disconnectedCallback();
    clearInterval(this._timer);
    this._unsubscribe?.();
    this._unsubscribe = undefined;
  }
  private _refresh = () => {
    void this._load();
  };
  private async _subscribe() {
    const hass = this.hass;
    if (!hass?.connection || this._unsubscribe || this._subscribing) return;
    this._subscribing = true;
    try {
      const stop = await hass.connection.subscribeMessage(this._refresh, {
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
  protected _load(): Promise<void> {
    this._latest = this._fetch();
    return this._latest;
  }

  private async _fetch(): Promise<void> {
    if (!this.hass || !this._config) return;
    if (!this._started) {
      try {
        await this.hass.loadBackendTranslation("exceptions", "arbeitszeit");
      } catch {}
    }
    this._started = true;
    const request = ++this._request;
    try {
      const data = await this.hass.callWS<Data>(this.message());
      if (request !== this._request) return this._latest;
      if (!this.accepts(data)) return;
      this._data = data;
      this._error = undefined;
    } catch (err) {
      if (request !== this._request) return this._latest;
      this.failed();
      this._error = errorMessage(err);
    }
  }
  protected _link(content: TemplateResult) {
    return canOpen(this.hass!)
      ? html`<a class="open" href="/arbeitszeit">${content}</a>`
      : content;
  }

  protected _shown = async () => {
    await this._load();
    await this.updateComplete;
  };

  protected _errorText(err: unknown): string {
    return errorMessage(err, (key, values) => this.hass!.localize(key, values));
  }
  protected async _act(call: () => Promise<unknown>) {
    this._actionError = undefined;
    try {
      await call();
    } catch (err) {
      this._actionError = this._errorText(err);
      return;
    }
    await this._load();
  }
  protected _flag(name: string): boolean {
    return this._config?.[name] !== false;
  }
  protected _renderError(message?: string) {
    return message
      ? html`<div class="error" data-error role="alert">${message}</div>`
      : nothing;
  }
  render(): TemplateResult | typeof nothing {
    const title = this._config?.title ?? this.defaultTitle;
    let content;
    const stale = this.keepsData && this._data !== undefined;
    if (!this.hass || (this._error && !stale)) {
      content = html`<div class="unavailable" data-unavailable>
        ${this._error || "Warte auf Home Assistant …"}
      </div>`;
    } else if (!this._data) {
      content = html`<p class="meta">Lädt …</p>`;
    } else {
      content = html`${this._renderError(this._error)}${this._renderError(this._actionError)}${this.body(this._data)}`;
    }
    const linked =
      this.opensPanel && this._data !== undefined && canOpen(this.hass!);
    return html`<div
      class="card ${linked ? "linked" : ""}"
      @click=${linked ? openPanel : nothing}
    >
      ${title ? html`<h2 class="title">${title}</h2>` : nothing}${content}
    </div>`;
  }
  static styles: CSSResultGroup = cardStyles;
}
