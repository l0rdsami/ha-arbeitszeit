import { LitElement, css, html } from "lit";
import type { CardConfig } from "./base";

export interface Switch {
  name: string;
  label: string;
  /** What the card assumes when the option is not in the config. */
  fallback: boolean;
}

/** One visual editor for every card: a title plus a few switches. */
export class ArbeitszeitCardEditor extends LitElement {
  static properties = {
    hass: { attribute: false },
    _config: { state: true },
  };

  declare hass?: unknown;
  declare private _config?: CardConfig;
  protected switches: Switch[] = [];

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
      ${this.switches.map((s) => {
        const value = config[s.name];
        const on = typeof value === "boolean" ? value : s.fallback;
        return html`<label class="row check"
          ><input
            type="checkbox"
            data-field=${s.name}
            .checked=${on}
            @change=${(e: Event) =>
              this._switch(s.name, (e.target as HTMLInputElement).checked)}
          />
          ${s.label}</label
        >`;
      })}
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

export function editorFor(switches: Switch[]) {
  return class extends ArbeitszeitCardEditor {
    protected switches = switches;
  };
}
