import { LitElement, css, html } from "lit";
import type { CardConfig } from "./base";
export class ArbeitszeitCardEditor extends LitElement {
  static properties = {
    _config: { state: true },
  };
  declare private _config?: CardConfig;
  protected switches: Record<string, string> = {};
  setConfig(config: CardConfig) {
    this._config = { ...config };
  }
  private _emit(config: CardConfig) {
    this._config = config;
    this.dispatchEvent(
      new CustomEvent("config-changed", {
        detail: { config },
        bubbles: true,
        composed: true,
      }),
    );
  }
  private _title(value: string) {
    const config = { ...this._config! };
    if (value === "") delete config.title;
    else config.title = value;
    this._emit(config);
  }
  private _switch(name: string, value: boolean) {
    this._emit({ ...this._config!, [name]: value });
  }
  render() {
    const config = this._config;
    if (!config) return html``;
    return html`<div class="editor">
      <label class="row"
        >Titel
        <input
          type="text"
          data-field="title"
          .value=${typeof config.title === "string" ? config.title : ""}
          @input=${(e: Event) => this._title((e.target as HTMLInputElement).value)}
      /></label>
      ${Object.entries(this.switches).map(
        ([name, label]) =>
          html`<label class="row check"
            ><input
              type="checkbox"
              data-field=${name}
              .checked=${config[name] !== false}
              @change=${(e: Event) => this._switch(name, (e.target as HTMLInputElement).checked)}
            />
            ${label}</label
          >`,
      )}
    </div>`;
  }
  static styles = css`
    .editor {
      display: flex;
      flex-direction: column;
      gap: 12px;
    }
    .row {
      display: flex;
      flex-direction: column;
      gap: 4px;
      font-size: 14px;
    }
    .row.check {
      flex-direction: row;
      align-items: center;
      gap: 8px;
    }
    input[type="text"] {
      font: inherit;
      padding: 8px;
      border: 1px solid var(--divider-color);
      border-radius: 8px;
      background: var(--card-background-color, #fff);
      color: var(--primary-text-color);
    }
  `;
}
export function editorFor(switches: Record<string, string>) {
  return class extends ArbeitszeitCardEditor {
    protected switches = switches;
  };
}
