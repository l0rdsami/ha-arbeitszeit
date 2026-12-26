import { defineElement } from "../boot";
import { html, nothing } from "lit";
import { repeat } from "lit/directives/repeat.js";
import { hourMinutes } from "../logic/edit";
import {
  formatDay,
  formatHours,
  hoursUnit,
  weekdayIndex,
  weekdayShort,
} from "../logic/format";
import type { EinsatzQuestion } from "../types";
import { FormElement, button, errorBox, hoursField } from "./form";

interface Done {
  call: EinsatzQuestion;
  words: string;
  back: Record<string, unknown>;
  shown: Record<string, unknown>;
  height: number;
}
const CHANGED = "Inzwischen geändert, nicht zurückgenommen.";
const order = (q: EinsatzQuestion) =>
  `${q.form_handed_in ? 1 : 0} ${q.date} ${q.start_time}`;
const counted = (n: number, one: string, many: string) =>
  n ? [`${n} ${n === 1 ? one : many}`] : [];

export class OpenCalls extends FormElement {
  static properties = {
    ...FormElement.properties,
    calls: { attribute: false },
    today: { attribute: false },
    reload: { attribute: false },
    _unfolded: { state: true },
    _row: { state: true },
    _done: { state: true },
    _hours: { state: true },
  };
  declare calls: EinsatzQuestion[];
  declare today: string;
  declare reload: () => Promise<void>;
  declare private _unfolded: boolean;
  declare private _row?: string;
  declare private _done: Record<string, Done>;
  declare private _hours: Record<string, string>;
  constructor() {
    super();
    this._unfolded = false;
    this._done = {};
    this._hours = {};
  }
  disconnectedCallback() {
    super.disconnectedCallback();
    this._fold(false);
  }
  private _fold(unfolded: boolean) {
    this._unfolded = unfolded;
    this._row = undefined;
    this._done = {};
  }
  private _element(id: string) {
    return this.querySelector<HTMLElement>(`[data-einsatz-question="${id}"]`);
  }
  private async _change(
    call: EinsatzQuestion,
    words: string,
    data: Record<string, unknown>,
    back: Record<string, unknown>,
    shown: Record<string, unknown>,
  ) {
    const id = call.session_id;
    const height = this._element(id)?.offsetHeight ?? 0;
    const sent = await this.send(() =>
      this.service("edit_einsatz", { session_id: id, ...data }),
    );
    if (!sent) return this.reload();
    this._done = {
      ...this._done,
      [id]: { call, words, back, shown, height },
    };
    this._row = undefined;
    delete this._hours[id];
    await this.reload();
    await this.focusOn(`[data-einsatz-question="${id}"] [data-action=undo]`);
  }
  private async _undo(id: string) {
    const { back, shown } = this._done[id];
    let answer: { conflicts?: unknown[] } | undefined;
    const sent = await this.send(async () => {
      answer = await this.hass!.callWS({
        type: "arbeitszeit/save_session",
        session_id: id,
        ...back,
        shown,
      });
    });
    await this.reload();
    if (!sent) return;
    if (answer?.conflicts?.length) this._error = CHANGED;
    const rest = { ...this._done };
    delete rest[id];
    this._done = rest;
    await this.focusOn(`[data-einsatz-question="${id}"] .head`);
  }
  private _credit(call: EinsatzQuestion) {
    const typed = this._hours[call.session_id]?.trim();
    if (!typed) return;
    const minutes = hourMinutes(typed);
    void this._change(
      call,
      `${minutes === null ? typed : formatHours(minutes / 60)} h gespeichert`,
      { employer_credit_hours: typed },
      { clear_employer_credit: true, no_credit: false },
      { no_credit: false, employer_minutes: minutes },
    );
  }
  private _none(call: EinsatzQuestion) {
    return this._change(
      call,
      "Nicht angerechnet",
      { no_credit: true },
      { no_credit: false },
      { no_credit: true, employer_minutes: null },
    );
  }
  private _handIn(call: EinsatzQuestion, day: string | null) {
    const set = (value: string | null | undefined) =>
      value ? { form_handed_in: value } : { clear_form_handed_in: true };
    return this._change(
      call,
      day ? "Abgegeben" : "Formular wieder offen",
      set(day),
      set(call.form_handed_in),
      { form_handed_in: day },
    );
  }
  private _status(call: EinsatzQuestion) {
    if (call.form_handed_in === null) return "Formular offen";
    return call.form_handed_in
      ? `Gutschrift offen seit ${formatDay(call.form_handed_in, this.today)}`
      : "Gutschrift offen";
  }
  private _span(q: EinsatzQuestion) {
    return `${weekdayShort(weekdayIndex(q.date))} ${formatDay(q.date, this.today)} ${q.start_time}–${q.end_time}`;
  }
  private _renderForm(call: EinsatzQuestion) {
    const id = call.session_id;
    return html`<form
      class="actions"
      @submit=${(e: Event) => {
        e.preventDefault();
        this._credit(call);
      }}
    >
      ${hoursField(
        `credit-${id}`,
        "Stunden laut Arbeitgeber",
        this._hours[id] ?? "",
        (value) => (this._hours = { ...this._hours, [id]: value }),
        {
          placeholder: "z. B. 1:30",
          aria: `Gutschrift für ${this._span(call)}`,
        },
      )}
      <button
        type="submit"
        data-action="save-credit"
        ?disabled=${!this._hours[id]?.trim()}
      >
        Speichern
      </button>
      ${
        call.form_handed_in === null
          ? button("handed-in", "Abgegeben", () =>
              this._handIn(call, this.today),
            )
          : call.form_handed_in
            ? button("not-handed-in", "Doch nicht abgegeben", () =>
                this._handIn(call, null),
              )
            : nothing
      }
      ${button("credit-none", "Nicht angerechnet", () => this._none(call))}
      <span class="meta">geschätzt ${hoursUnit(call.estimate_h!)}</span>
    </form>`;
  }
  private _renderCall(id: string) {
    const current = this.calls.find((c) => c.session_id === id);
    const done = this._done[id];
    const call = current ?? done.call;
    const open = this._row === id;
    return html`<div
      class="call"
      data-call=${id}
      data-einsatz-question=${id}
      style=${done ? `min-height:${done.height}px` : ""}
    >
      ${
        current
          ? html`<button
              type="button"
              class="head"
              aria-expanded=${open}
              @click=${() => (this._row = open ? undefined : id)}
            >
              ${this._span(call)}${done ? "" : ` · ${this._status(call)}`}
            </button>`
          : html`<div class="head">${this._span(call)}</div>`
      }
      ${
        done
          ? html`<div class="line">
              <span role="status">${done.words}</span>
              <span class="end"
                >${button("undo", "Rückgängig", () => this._undo(id))}</span
              >
            </div>`
          : nothing
      }
      ${current && open ? this._renderForm(current) : nothing}
    </div>`;
  }
  render() {
    const done = Object.values(this._done);
    if (!this.calls.length && !done.length) return nothing;
    const forms = this.calls.filter((c) => c.form_handed_in === null).length;
    const words = [
      ...counted(forms, "Formular offen", "Formulare offen"),
      ...counted(
        this.calls.length - forms,
        "Gutschrift offen",
        "Gutschriften offen",
      ),
    ];
    const rows = new Map(
      [...this.calls, ...done.map((d) => d.call)].map((c) => [c.session_id, c]),
    );
    const ids = [...rows.values()]
      .sort((a, b) => order(a).localeCompare(order(b)))
      .map((c) => c.session_id);
    return html`<section class="box calls az">
      <button
        type="button"
        class="fold"
        data-action="calls"
        aria-expanded=${this._unfolded}
        @click=${() => this._fold(!this._unfolded)}
      >
        <strong>${words.join(" · ") || "Nichts mehr offen"}</strong>
        <span aria-hidden="true">${this._unfolded ? "▴" : "▾"}</span>
      </button>
      ${errorBox(this._error)}
      ${
        this._unfolded
          ? repeat(
              ids,
              (id) => id,
              (id) => this._renderCall(id),
            )
          : nothing
      }
    </section>`;
  }
}
defineElement("arbeitszeit-open-calls", OpenCalls);
