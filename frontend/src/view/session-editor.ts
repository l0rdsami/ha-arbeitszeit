import { html, nothing } from "lit";
import {
  buildEditSession,
  buildEinsatz,
  buildShown,
  chosenDays,
  conflictText,
  creditsNextDay,
  draftKeys,
  duration,
  employerText,
  mineOf,
  retimed,
  showValue,
  validTime,
  type Clash,
  type Conflict,
  type Draft,
} from "../logic/edit";
import { weekdayName } from "../logic/format";
import { addDays, daysBetween } from "../logic/week";
import type { BreakView, SessionView } from "../types";
import {
  BAD_TIME,
  FormElement,
  button,
  checkField,
  errorBox,
  hoursField,
  textField,
  timeField,
} from "./form";
import { DELETED } from "./labels";
const alarmEnds = (s: SessionView) => s.ends_with_alarm && !s.alarm_unanswered;
export class SessionEditor extends FormElement {
  static properties = {
    ...FormElement.properties,
    session: { attribute: false },
    showBreaks: { attribute: false },
    crediting: { attribute: false },
    today: { attribute: false },
    _draft: { state: true },
    _confirming: { state: true },
    _clashes: { state: true },
  };
  declare session: SessionView;
  declare showBreaks: boolean;
  declare crediting: boolean;
  declare today: string;
  declare private _draft: Draft;
  declare private _confirming: boolean;
  declare private _clashes: Clash[];
  private _opened?: SessionView;
  private _rebased: Record<string, unknown> = {};
  private _keep = false;
  constructor() {
    super();
    this._draft = {};
    this._confirming = false;
    this._clashes = [];
  }
  willUpdate() {
    if (this.dirty || this._clashes.length) return;
    this._opened = this.session;
    this._rebased = {};
  }
  get dirty() {
    return Object.keys(this._draft).length > 0;
  }
  private _set(change: Draft) {
    this._draft = { ...this._draft, ...change };
  }
  private async _save() {
    const session = this.session;
    const draft = alarmEnds(session)
      ? { ...this._draft, end: undefined, endDay: undefined }
      : this._draft;
    const start = draft.start ?? session.start_time;
    const end = draft.end ?? session.end_time ?? "";
    if (!validTime(start) || (end !== "" && !validTime(end)))
      return (this._error = BAD_TIME);
    if (end === "" && !session.running)
      return (this._error = "Bitte ein Ende eingeben.");
    const data = {
      ...buildEditSession(session, draft),
      ...(session.kind === "einsatz" && buildEinsatz(session, draft)),
    };
    if (!("session_id" in data)) return (this._error = "Nichts geändert.");
    const shown = buildShown(this._opened ?? session, data, this._rebased);
    const message = { type: "arbeitszeit/save_session", ...data, shown };
    let answer: { conflicts?: Conflict[] } | undefined;
    const saved = await this.send(async () => {
      answer = await this.hass!.callWS(message);
    });
    if (!saved) return this.emit("az-changed");
    if (answer?.conflicts?.length)
      this._clashes = answer.conflicts.map((c) => ({
        ...c,
        mine: mineOf(c.field, data),
      }));
    else this.emit("az-done", "Gespeichert");
  }
  private async _resolve(clash: Clash, mine: boolean) {
    this._rebased[clash.field] = clash.stored;
    this._clashes = this._clashes.filter((c) => c !== clash);
    if (!mine) {
      const draft = { ...this._draft };
      for (const key of draftKeys(clash.field)) delete draft[key];
      this._draft = draft;
      this.emit("az-changed");
    }
    this._keep ||= mine;
    if (this._clashes.length)
      return this.focusOn(`[data-conflict=${this._clashes[0].field}]`);
    if (!this._keep) return this.focusOn("[data-action=save]");
    this._keep = false;
    await this._save();
  }
  private _renderClashes() {
    const session = this._opened ?? this.session;
    const data = {
      ...buildEditSession(this.session, this._draft),
      ...(session.kind === "einsatz" &&
        buildEinsatz(this.session, this._draft)),
    };
    return this._clashes.map((c) => {
      const own = mineOf(c.field, data);
      const mine = own === undefined ? c.mine : own;
      return html`<div
        class="conflict"
        role="alert"
        tabindex="-1"
        data-conflict=${c.field}
      >
        <p>${conflictText(session, c)}</p>
        <div class="actions">
          ${button("keep-mine", `Meinen Wert speichern (${showValue(session, c.field, mine)})`, () => this._resolve(c, true), "primary")}
          ${button("take-stored", `${showValue(session, c.field, c.stored)} übernehmen`, () => this._resolve(c, false))}
        </div>
      </div>`;
    });
  }
  private async _ask(confirming: boolean) {
    this._confirming = confirming;
    await this.focusOn(
      `[data-action=${confirming ? "cancel-delete" : "delete"}]`,
    );
  }
  private async _delete() {
    this._confirming = false;
    const data = { session_id: this.session.id };
    if (await this.send(() => this.service("delete_session", data)))
      this.emit("az-done", DELETED);
    else await this.focusOn("[data-action=delete]");
  }
  private async _confirmCall() {
    const message = {
      type: "arbeitszeit/confirm_session",
      session_id: this.session.id,
    };
    if (!(await this.send(() => this.hass!.callWS(message)))) return;
    this.emit("az-changed", "Bestätigt");
    await this.focusOn("[data-action=save]");
  }
  private async _setBreak(brk: BreakView, deduct: boolean) {
    const message = {
      type: "arbeitszeit/set_break",
      break_id: brk.id,
      deduct,
      shown: brk.status,
    };
    if (!(await this.send(() => this.hass!.callWS(message))))
      return this.emit("az-changed");
    this.emit("az-changed", "Gespeichert");
    await this.focusOn(`[data-pause="${brk.id}"] button`);
  }
  private _renderDay(which: "start" | "end") {
    const days = chosenDays(this.session, this._draft);
    const chosen = days[which];
    const open =
      which === "end" && this.session.running
        ? Array.from(
            { length: daysBetween(this.session.date, this.today) + 1 },
            (_, i) => i,
          )
        : [];
    const options = [...new Set([0, 1, chosen, ...open])].sort((a, b) => a - b);
    const set = (value: number) =>
      this._set(which === "start" ? { startDay: value } : { endDay: value });
    return html`<label class="field"
      >${which === "start" ? "Tag des Beginns" : "Tag des Endes"}
      <select
        data-field="${which}-day"
        @change=${(e: Event) => set(Number((e.target as HTMLSelectElement).value))}
      >
        ${options.map(
          (day) =>
            html`<option value=${day} .selected=${day === chosen}>
              ${weekdayName(addDays(this.session.date, day))}
            </option>`,
        )}
      </select></label
    >`;
  }
  private _renderTimes() {
    const session = this.session;
    const draft = this._draft;
    const days = chosenDays(session, draft);
    const overnight =
      days.stored > 0 ||
      days.before ||
      draft.startDay !== undefined ||
      draft.endDay !== undefined ||
      (session.running && this.today > session.date);
    return html`<div class="fields">
        ${timeField("start", "Beginn", draft.start ?? session.start_time, (start) => this._set({ start }))}
        ${overnight ? this._renderDay("start") : nothing}
      </div>
      <div class="fields">
        ${
          alarmEnds(session)
            ? html`<p class="meta">Endet mit dem Alarm</p>`
            : html`${timeField("end", "Ende", draft.end ?? session.end_time ?? "", (end) => this._set({ end }))}
              ${overnight ? this._renderDay("end") : nothing}`
        }
      </div>`;
  }
  private _renderDuration() {
    const session = this.session;
    const draft = this._draft;
    const days = chosenDays(session, draft);
    const end = draft.end ?? session.end_time;
    if (alarmEnds(session) || end === null) return nothing;
    if (!retimed(session, draft) && days.end <= days.start) return nothing;
    const hours = duration(
      days.end - days.start,
      draft.start ?? session.start_time,
      end,
    );
    return hours === null
      ? nothing
      : html`<p class="meta" data-duration>Dauer ${hours} h</p>`;
  }
  private _renderCreditDay() {
    const session = this.session;
    if (!this.crediting) return nothing;
    if (session.too_long)
      return html`<p class="warn">
        Zu lang für einen Anrechnungstag: Dieser Einsatz wird nicht angerechnet.
      </p>`;
    const changed = retimed(session, this._draft);
    if (!session.crosses_cutoff) {
      if (!session.confirmed || changed) return nothing;
      const hours = this._draft.hours ?? employerText(session.employer_minutes);
      const limit = hours.trim() ? "" : ", höchstens bis zum Soll";
      return html`<p class="meta">
        Zählt für ${weekdayName(session.credit_date!)}${limit}.
      </p>`;
    }
    if (changed)
      return html`<p class="meta">Anrechnungstag nach dem Speichern wählen</p>`;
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
        ${hoursField(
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
    const answer = (
      action: string,
      label: string,
      deduct: boolean,
      describe: string,
    ) =>
      html`<button
        type="button"
        data-action=${action}
        aria-label="${times}: ${describe}"
        @click=${() => this._setBreak(brk, deduct)}
      >
        ${label}
      </button>`;
    const state = brk.status === "deducted" ? "Abgezogen" : "Zählt als Arbeit";
    return html`<div class="line" data-pause=${brk.id}>
      ${
        brk.status === "pending"
          ? html`<span>${times} · offen</span>
              ${answer("deduct-break", "Abziehen", true, "abziehen")}
              ${answer("keep-break", "War Arbeit", false, "war Arbeit")}`
          : html`<span>${times}</span>
              ${answer("toggle-break", `${state} ⇄`, brk.status !== "deducted", `${state}, umschalten`)}`
      }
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
      ${this._renderTimes()} ${this._renderDuration()}
      <div class="fields">
        ${textField("note", "Notiz", draft.note ?? session.note, (note) => this._set({ note }), { cls: "grow" })}
      </div>
      ${session.kind === "einsatz" ? this._renderEinsatz() : nothing}
      ${this.showBreaks ? session.breaks.map((b) => this._renderBreak(b)) : nothing}
      ${errorBox(this._error)} ${this._renderClashes()}
      <div class="actions">
        <button type="submit" class="primary" data-action="save">
          Speichern
        </button>
        ${button("cancel", "Abbrechen", () => this.emit("az-done"))}
        <span class="end">
          ${
            this._confirming
              ? html`${button("confirm-delete", "Wirklich löschen", () => this._delete(), "danger")}
                ${button("cancel-delete", "Nein", () => this._ask(false))}`
              : button(
                  "delete",
                  "Löschen",
                  () => this._ask(true),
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
