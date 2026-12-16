import { html, nothing } from "lit";
import {
  buildEditSession,
  buildEinsatz,
  creditsNextDay,
  employerText,
  endDate,
  parseTime,
  validTime,
  type Draft,
} from "../logic/edit";
import { formatDay, weekdayName } from "../logic/format";
import { addDays } from "../logic/week";
import type { BreakView, SessionView } from "../types";
import {
  BAD_TIME,
  FormElement,
  button,
  checkField,
  errorBox,
  textField,
  timeField,
} from "./form";
export class SessionEditor extends FormElement {
  static properties = {
    ...FormElement.properties,
    session: { attribute: false },
    showBreaks: { attribute: false },
    _draft: { state: true },
    _confirming: { state: true },
  };
  declare session: SessionView;
  declare showBreaks: boolean;
  declare private _draft: Draft;
  declare private _confirming: boolean;
  constructor() {
    super();
    this._draft = {};
    this._confirming = false;
  }
  private _set(change: Draft) {
    this._draft = { ...this._draft, ...change };
  }
  private async _save() {
    const session = this.session;
    const draft = this._draft;
    const start = draft.start ?? session.start_time;
    const end = draft.end ?? session.end_time ?? "";
    if (!validTime(start) || (end !== "" && !validTime(end)))
      return (this._error = BAD_TIME);
    if (end === "" && !session.running)
      return (this._error = "Bitte ein Ende eingeben.");
    const times = buildEditSession(session, draft);
    const einsatz =
      session.kind === "einsatz" ? buildEinsatz(session, draft) : null;
    if (!times && !einsatz) return (this._error = "Nichts geändert.");
    const saved = await this.send(async () => {
      if (times) await this.service("edit_session", times);
      if (einsatz) await this.service("edit_einsatz", einsatz);
    });
    this.emit(saved ? "az-done" : "az-changed", saved ? "Gespeichert" : "");
  }
  private async _delete() {
    this._confirming = false;
    const data = { session_id: this.session.id };
    if (await this.send(() => this.service("delete_session", data)))
      this.emit("az-done", "Gelöscht");
  }
  private async _confirmCall() {
    const { date, start_time } = this.session;
    const data = { alarm_time: `${date} ${start_time}:00` };
    if (await this.send(() => this.service("confirm_einsatz", data)))
      this.emit("az-changed", "Bestätigt");
  }
  private async _toggle(brk: BreakView) {
    const message = {
      type: "arbeitszeit/set_break",
      break_id: brk.id,
      deduct: brk.status !== "deducted",
    };
    if (await this.send(() => this.hass!.callWS(message)))
      this.emit("az-changed", "Gespeichert");
  }
  private _renderEndHint() {
    const session = this.session;
    const start = parseTime(this._draft.start ?? session.start_time);
    const end = parseTime(this._draft.end ?? session.end_time ?? "");
    if (!start || !end) return nothing;
    const date = buildEditSession(session, this._draft)?.end;
    const last =
      typeof date === "string" ? date.slice(0, 10) : session.end_date;
    if (!last || last === session.date) return nothing;
    const next = endDate(session.date, start, end) === addDays(session.date, 1);
    return html`<p class="meta">
      ${next ? "Ende am Folgetag" : `Ende am ${formatDay(last)}`}
    </p>`;
  }
  private _renderCreditDay() {
    const session = this.session;
    if (session.too_long)
      return html`<p class="warn">
        Zu lang für einen Anrechnungstag: Dieser Einsatz wird nicht angerechnet.
      </p>`;
    if (!session.crosses_cutoff) {
      const date = session.credit_date!;
      const reason =
        date === session.date ? "" : ", weil er nach 22 Uhr begann";
      return html`<p class="meta">Zählt für ${weekdayName(date)}${reason}.</p>`;
    }
    const chosen = this._draft.nextDay ?? creditsNextDay(session);
    const choice = (name: string, next: boolean) =>
      html`<label class="check"
        ><input
          type="radio"
          name="credit-${session.id}"
          data-field=${name}
          .checked=${chosen === next}
          @change=${() => this._set({ nextDay: next })}
        />
        ${weekdayName(addDays(session.date, next ? 1 : 0))}</label
      >`;
    return html`<fieldset>
        <legend>Anrechnungstag</legend>
        ${choice("next-day-no", false)} ${choice("next-day-yes", true)}
      </fieldset>
      ${
        chosen === undefined
          ? html`<p class="warn">
              Noch nicht angerechnet: Bitte den Anrechnungstag wählen.
            </p>`
          : nothing
      }`;
  }
  private _renderEinsatz() {
    const session = this.session;
    const credit = this._draft.credit ?? !session.no_credit;
    return html`${
        session.confirmed
          ? nothing
          : html`<div class="line">
              <span class="warn">Unbestätigt: zählt noch nicht.</span>
              ${button("confirm-einsatz", "Einsatz bestätigen", () => this._confirmCall())}
            </div>`
      }
      ${checkField("credit", "Als Arbeitszeit anrechnen", credit, (value) => this._set({ credit: value }))}
      <div class="fields">
        ${textField(
          "hours",
          "Stunden laut Arbeitgeber (optional)",
          this._draft.hours ?? employerText(session.employer_minutes),
          (value) => this._set({ hours: value }),
          { placeholder: "0:45" },
        )}
      </div>
      ${credit ? this._renderCreditDay() : nothing}`;
  }
  private _renderBreak(brk: BreakView) {
    const times = `Pause ${brk.start_time}–${brk.end_time}`;
    const state = brk.status === "deducted" ? "Abgezogen" : "Zählt als Arbeit";
    return html`<div class="line">
      <span>${times}</span>
      <button
        type="button"
        data-action="toggle-break"
        aria-label="${times}: ${state}, umschalten"
        @click=${() => this._toggle(brk)}
      >
        ${state} <span aria-hidden="true">⇄</span>
      </button>
    </div>`;
  }
  render() {
    const session = this.session;
    const draft = this._draft;
    return html`<form
      class="editor"
      @submit=${(e: Event) => {
        e.preventDefault();
        void this._save();
      }}
    >
      <div class="fields">
        ${timeField("start", "Beginn", draft.start ?? session.start_time, (start) => this._set({ start }))}
        ${timeField("end", "Ende", draft.end ?? session.end_time ?? "", (end) => this._set({ end }))}
        ${textField("note", "Notiz", draft.note ?? session.note, (note) => this._set({ note }), { cls: "grow" })}
      </div>
      ${this._renderEndHint()}
      ${session.kind === "einsatz" ? this._renderEinsatz() : nothing}
      ${this.showBreaks ? session.breaks.map((b) => this._renderBreak(b)) : nothing}
      ${errorBox(this._error)}
      <div class="actions">
        <button type="submit" class="primary" data-action="save">
          Speichern
        </button>
        ${button("cancel", "Abbrechen", () => this.emit("az-done"))}
        <span class="end">
          ${
            this._confirming
              ? html`${button("confirm-delete", "Wirklich löschen", () => this._delete(), "danger")}
                ${button("cancel-delete", "Nein", () => (this._confirming = false))}`
              : button(
                  "delete",
                  "Löschen",
                  () => (this._confirming = true),
                  "danger-text",
                )
          }
        </span>
      </div>
    </form>`;
  }
}
if (!customElements.get("arbeitszeit-session-editor"))
  customElements.define("arbeitszeit-session-editor", SessionEditor);
