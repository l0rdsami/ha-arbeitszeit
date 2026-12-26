import { LitElement, html, nothing } from "lit";
import {
  errorMessage,
  hourMinutes,
  hoursPreview,
  parseTime,
} from "../logic/edit";
import { formatDay, weekdayShort, weekdayIndex } from "../logic/format";
import type { Hass, Overlap, Overlaps } from "../types";
import { KIND } from "./labels";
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
export const errorBox = (message?: string) =>
  message
    ? html`<div class="error" data-error role="alert">${message}</div>`
    : nothing;
export const BAD_TIME = "Bitte die Uhrzeit als HH:MM eingeben.";
const LONG_MINUTES = 12 * 60;
export const longTime = (hours: string | null) =>
  hours !== null && hourMinutes(hours)! > LONG_MINUTES ? hours : null;
export type Cut = { cut_work: true; cut_token?: string };
type Question = { next: (cut?: Cut) => unknown } & (
  { long: string } | (Overlaps & { sessions: Overlap[] })
);
const named = (s: Overlap) =>
  `${KIND[s.kind]} ${weekdayShort(weekdayIndex(s.date))} ${formatDay(s.date)} ${s.start_time}–${s.end_time ?? "läuft"}`;
export abstract class FormElement extends LitElement {
  static properties = {
    hass: { attribute: false },
    _error: { state: true },
    _question: { state: true },
  };
  declare hass?: Hass;
  declare protected _error?: string;
  declare protected _errorKey?: string;
  declare protected _question?: Question;
  protected backTo = "[data-action=save]";
  private _sending = false;
  createRenderRoot() {
    this.addEventListener("input", this._edited);
    this.addEventListener("change", this._edited);
    return this;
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
  private async _overlapping(query: object): Promise<Overlaps | undefined> {
    try {
      return await this.hass!.callWS<Overlaps>({
        type: "arbeitszeit/overlaps",
        ...query,
      });
    } catch (err) {
      if ((err as { code?: string }).code === "unknown_command") return {};
      this._error = this.refusal(err);
    }
  }
  protected async guard(
    long: string | null,
    query: object | null,
    next: (cut?: Cut) => unknown,
  ): Promise<void> {
    this._question = undefined;
    if (long) {
      this._question = { long, next: () => this.guard(null, query, next) };
    } else {
      const found = query ? await this._overlapping(query) : {};
      if (!found) return;
      const { sessions, token } = found;
      if (!sessions?.length) return void (await next());
      const answered = async (cut?: Cut) => {
        const with_token = cut && token ? { ...cut, cut_token: token } : cut;
        await next(with_token);
        if (cut && this._errorKey === "overlaps_changed")
          await this.guard(null, query, next);
      };
      this._question = { ...found, sessions, next: answered };
    }
    await this.focusOn(".conflict button");
  }
  private _renderOverlap(
    { sessions, cuttable = true }: Overlaps & { sessions: Overlap[] },
    answer: (cut?: Cut) => unknown,
    cancel: unknown,
  ) {
    const gone = cuttable ? sessions.filter((s) => s.gone) : [];
    return html`<div class="conflict" role="alert" data-overlap>
      <p>Überschneidet sich mit ${sessions.map(named).join(", ")}.</p>
      ${
        gone.length
          ? html`<p>
              Beim Kürzen:
              ${gone.map((s) => `${s.start_time}–${s.end_time ?? "läuft"}`).join(", ")}
              entfällt.
            </p>`
          : nothing
      }
      <div class="actions">
        ${
          cuttable
            ? button(
                "cut-work",
                "Arbeit kürzen",
                () => answer({ cut_work: true }),
                "primary",
              )
            : nothing
        }
        ${button("keep-both", "Beides behalten", () => answer())} ${cancel}
      </div>
    </div>`;
  }
  protected renderQuestion() {
    const question = this._question;
    if (!question) return nothing;
    const answer = (cut?: Cut) => {
      this._question = undefined;
      return question.next(cut);
    };
    const cancel = button("keep-editing", "Abbrechen", () => {
      this._edited();
      void this.focusOn(this.backTo);
    });
    return "long" in question
      ? html`<div class="conflict" role="alert" data-long>
          <p>Die Arbeit dauert ${question.long} h. So speichern?</p>
          <div class="actions">
            ${button("save-long", "So speichern", () => answer(), "primary")}
            ${cancel}
          </div>
        </div>`
      : this._renderOverlap(question, answer, cancel);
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
