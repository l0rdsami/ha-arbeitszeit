import { LitElement, html, nothing } from "lit";
import { errorMessage, hoursPreview, parseTime } from "../logic/edit";
import type { Hass } from "../types";
export const button = (
  action: string,
  label: unknown,
  click: () => unknown,
  cls = "",
) =>
  html`<button type="button" class=${cls} data-action=${action} @click=${click}>
    ${label}
  </button>`;
export function textField(
  name: string,
  label: string,
  value: string,
  set: (value: string) => void,
  { type = "text", mode = "text", placeholder = "", cls = "", aria = "" } = {},
) {
  return html`<label class="field ${cls}"
    >${label}
    <input
      type=${type}
      inputmode=${mode}
      placeholder=${placeholder}
      autocomplete="off"
      aria-label=${aria || nothing}
      data-field=${name}
      .value=${value}
      @input=${(e: Event) => set((e.target as HTMLInputElement).value)}
  /></label>`;
}
export function hoursField(
  name: string,
  label: string,
  value: string,
  set: (value: string) => void,
  {
    negative = false,
    placeholder = "",
    cls = "",
    max = Infinity,
    aria = "",
  } = {},
) {
  const preview = hoursPreview(value, negative, max);
  return html`<div class="hours ${cls}">
    ${textField(name, label, value, set, { placeholder, aria })}
    ${
      preview === null
        ? nothing
        : html`<span class="meta" data-preview>= ${preview} h</span>`
    }
  </div>`;
}
function colons(input: HTMLInputElement) {
  const { value, selectionStart, selectionEnd } = input;
  const typed = value.replace(/[,.]/g, ":");
  if (typed === value) return value;
  input.value = typed;
  input.setSelectionRange(selectionStart, selectionEnd);
  return typed;
}
export const timeField = (
  name: string,
  label: string,
  value: string,
  set: (value: string) => void,
) =>
  html`<label class="field time"
    >${label}
    <input
      type="text"
      inputmode="numeric"
      placeholder="HH:MM"
      autocomplete="off"
      data-field=${name}
      .value=${value}
      @input=${(e: Event) => set(colons(e.target as HTMLInputElement))}
      @blur=${(e: Event) => {
        const input = e.target as HTMLInputElement;
        const time = parseTime(input.value);
        if (time === null || time === input.value) return;
        queueMicrotask(() => {
          if (!input.isConnected) return;
          input.value = time;
          set(time);
        });
      }}
  /></label>`;
export const checkField = (
  name: string,
  label: string,
  checked: boolean,
  set: (value: boolean) => void,
) =>
  html`<label class="check"
    ><input
      type="checkbox"
      data-field=${name}
      .checked=${checked}
      @change=${(e: Event) => set((e.target as HTMLInputElement).checked)}
    />
    ${label}</label
  >`;
export const errorBox = (message?: string) =>
  message
    ? html`<div class="error" data-error role="alert">${message}</div>`
    : nothing;
export const BAD_TIME = "Bitte die Uhrzeit als HH:MM eingeben.";
export abstract class FormElement extends LitElement {
  static properties = {
    hass: { attribute: false },
    _error: { state: true },
  };
  declare hass?: Hass;
  declare protected _error?: string;
  private _sending = false;
  createRenderRoot() {
    return this;
  }
  protected refusal(err: unknown): string {
    return errorMessage(err, (key, values) => this.hass!.localize(key, values));
  }
  protected async send(call: () => Promise<unknown>): Promise<boolean> {
    if (this._sending) return false;
    this._sending = true;
    this._error = undefined;
    try {
      await call();
      return true;
    } catch (err) {
      this._error = this.refusal(err);
      return false;
    } finally {
      this._sending = false;
    }
  }
  protected service(name: string, data: Record<string, unknown>) {
    return this.hass!.callService("arbeitszeit", name, data);
  }
  get dirty(): boolean {
    return false;
  }
  protected async focusOn(selector: string) {
    await this.updateComplete;
    this.querySelector<HTMLElement>(selector)?.focus();
  }
  protected emit(name: "az-changed" | "az-done", message = "") {
    this.dispatchEvent(new CustomEvent(name, { detail: message }));
  }
}
