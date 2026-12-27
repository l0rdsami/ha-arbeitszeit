import { property, state } from "lit/decorators.js";
import { LitElement, html, nothing } from "lit";
import {
  errorMessage,
  hourMinutes,
  hoursPreview,
  parseTime,
} from "../logic/edit";
import type { Hass, Overlap } from "../types";
import { KIND } from "./labels";
interface Aria {
  aria?: string;
  expanded?: boolean;
  pressed?: boolean;
}
export const button = (
  action: string,
  label: unknown,
  click: () => unknown,
  cls = "",
  { aria, expanded, pressed }: Aria = {},
) =>
  html`<button
    type="button"
    class=${cls}
    data-action=${action}
    aria-label=${aria ?? nothing}
    aria-expanded=${expanded ?? nothing}
    aria-pressed=${pressed ?? nothing}
    @click=${click}
  >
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
  { placeholder = "", cls = "", max = Infinity, aria = "" } = {},
) {
  const preview = hoursPreview(value, max);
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
export const selectField = (
  name: string,
  label: string,
  options: Record<string, string>,
  chosen: string,
  set: (value: string) => void,
) =>
  html`<label class="field"
    >${label}
    <select
      data-field=${name}
      @change=${(e: Event) => set((e.target as HTMLSelectElement).value)}
    >
      ${Object.entries(options).map(
        ([value, text]) =>
          html`<option value=${value} ?selected=${value === chosen}>
            ${text}
          </option>`,
      )}
    </select></label
  >`;
export const confirmButtons = (
  action: string,
  label: string,
  act: () => unknown,
  cancel: () => unknown,
) =>
  html`${button(`confirm-${action}`, label, act, "danger")}
  ${button(`cancel-${action}`, "Nein", cancel)}`;
export const clashBox = (
  key: string,
  words: unknown,
  mine: string,
  stored: string,
  resolve: (mine: boolean) => unknown,
) =>
  html`<div class="conflict" role="alert" tabindex="-1" data-conflict=${key}>
    <p>${words}</p>
    <div class="actions">
      ${button("keep-mine", `Meinen Wert speichern (${mine})`, () => resolve(true), "primary")}
      ${button("take-stored", `${stored} übernehmen`, () => resolve(false))}
    </div>
  </div>`;
export const durationLine = (hours: string | null) =>
  hours === null
    ? nothing
    : html`<p class="meta" data-duration>Dauer ${hours} h</p>`;
export const errorBox = (message?: string) =>
  message
    ? html`<div class="error" data-error role="alert">${message}</div>`
    : nothing;
export const entryList = (entries: string[]) =>
  entries.length
    ? html`<ul class="entries" data-entries>
        ${entries.map((line) => html`<li>${line}</li>`)}
      </ul>`
    : nothing;
export const BAD_TIME = "Bitte die Uhrzeit als HH:MM eingeben.";
const LONG_MINUTES = 12 * 60;
export const longTime = (hours: string | null) =>
  hours !== null && hourMinutes(hours)! > LONG_MINUTES ? hours : null;
type Question = { next: () => unknown } & (
  { long: string } | { sessions: Overlap[] }
);
const opened = new WeakMap<Element, number>();
let rendered = 0;
export function markNext(root: Node) {
  const open = [...(root as ParentNode).querySelectorAll(".conflict")];
  rendered++;
  for (const c of open) if (!opened.has(c)) opened.set(c, rendered);
  const last = Math.max(...open.map((c) => opened.get(c)!));
  const next = open.find((c) => opened.get(c) === last);
  for (const c of open) c.toggleAttribute("data-next", c === next);
}
const named = (s: Overlap) =>
  `${KIND[s.kind]} ${s.start_time}–${s.end_time ?? "läuft"}`;
export abstract class FormElement extends LitElement {
  @property({ attribute: false }) hass?: Hass;
  @state() protected _error?: string;
  protected _errorKey?: string;
  @state() protected _question?: Question;
  protected backTo = "[data-action=save]";
  private _sending = false;
  protected _keep = false;
  createRenderRoot() {
    this.addEventListener("input", this._edited);
    this.addEventListener("change", this._edited);
    return this;
  }
  updated() {
    markNext(this.getRootNode());
  }
  private _edited = () => {
    this._error = undefined;
    this._question = undefined;
  };
  protected refusal(err: unknown): string {
    return errorMessage(err, (key, values) => this.hass!.localize(key, values));
  }
  protected async send(call: () => Promise<unknown>): Promise<boolean> {
    if (this._sending) return false;
    this._sending = true;
    this._error = this._errorKey = undefined;
    try {
      await call();
      return true;
    } catch (err) {
      this._error = this.refusal(err);
      this._errorKey = (err as { translation_key?: string }).translation_key;
      return false;
    } finally {
      this._sending = false;
    }
  }
  protected service(name: string, data: Record<string, unknown>) {
    return this.hass!.callService("arbeitszeit", name, data, undefined, false);
  }
  private async _overlapping(query: object): Promise<Overlap[] | undefined> {
    try {
      const found = await this.hass!.callWS<{ sessions: Overlap[] }>({
        type: "arbeitszeit/overlaps",
        ...query,
      });
      return found.sessions ?? [];
    } catch (err) {
      this._error = this.refusal(err);
    }
  }
  protected async guard(
    long: string | null,
    query: object | null,
    next: () => unknown,
  ): Promise<void> {
    this._question = undefined;
    if (long) {
      this._question = { long, next: () => this.guard(null, query, next) };
    } else {
      const sessions = query ? await this._overlapping(query) : [];
      if (!sessions) return;
      if (!sessions.length) return void (await next());
      this._question = { sessions, next };
    }
    await this.focusOn(".conflict button");
  }
  protected renderQuestion() {
    const question = this._question;
    if (!question) return nothing;
    const answer = () => {
      this._question = undefined;
      return question.next();
    };
    const long = "long" in question;
    const cancel = button("keep-editing", "Abbrechen", () => {
      this._edited();
      void this.focusOn(this.backTo);
    });
    return html`<div
      class="conflict"
      role="alert"
      data-long=${long || nothing}
      data-overlap=${!long || nothing}
    >
      <p>
        ${
          "long" in question
            ? `Die Arbeit dauert ${question.long} h. So speichern?`
            : `Überschneidet sich mit ${question.sessions.map(named).join(", ")}. Diese Zeit zählt doppelt. Trotzdem speichern?`
        }
      </p>
      <div class="actions">
        ${button(long ? "save-long" : "save-anyway", long ? "So speichern" : "Trotzdem speichern", answer, "primary")}
        ${cancel}
      </div>
    </div>`;
  }
  protected renderForm(
    save: () => unknown,
    cancel: () => unknown,
    fields: unknown,
    { label = "", clashes = nothing as unknown, end = nothing as unknown } = {},
  ) {
    return html`<form
      class="editor"
      aria-label=${label || nothing}
      @submit=${(e: Event) => {
        e.preventDefault();
        void save();
      }}
    >
      ${fields} ${errorBox(this._error)} ${this.renderQuestion()} ${clashes}
      <div class="actions" ?hidden=${!!this._question}>
        <button type="submit" class="primary" data-action="save">
          Speichern
        </button>
        ${button("cancel", "Abbrechen", cancel)} ${end}
      </div>
    </form>`;
  }
  protected async settle(
    mine: boolean,
    next: string | undefined,
    save: () => unknown,
  ) {
    if (!mine) this.emit("az-changed");
    this._keep ||= mine;
    if (next) return this.focusOn(`[data-conflict="${next}"]`);
    if (!this._keep) return this.focusOn("[data-action=save]");
    this._keep = false;
    await save();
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
