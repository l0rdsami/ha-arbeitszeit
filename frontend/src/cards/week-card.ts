import { css, html, nothing } from "lit";
import { buildEditSession, validTime, type Edit } from "../logic/edit";
import { formatDay, weekLabel } from "../logic/format";
import { isCurrentWeek, shiftWeek } from "../logic/week";
import type { PendingBreak, SessionView, WeekData } from "../types";
import { ArbeitszeitCard } from "./base";
export interface Editing extends Edit {
  id: string;
}
export const weekStyles = css`
  .weeknav {
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 8px;
  }
  .weeknav .label {
    flex: 1;
    text-align: center;
    font-weight: 500;
  }
  ul {
    list-style: none;
    margin: 4px 0 8px;
    padding: 0;
  }
  .session {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    padding: 6px 0;
    border-top: 1px solid var(--divider-color);
  }
  .session.editing {
    flex-direction: column;
    align-items: stretch;
  }
  .times {
    font-variant-numeric: tabular-nums;
    font-weight: 500;
  }
  .kind.einsatz {
    color: var(--warning-color, #ff9800);
  }
  .fields {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
  .fields label {
    display: flex;
    flex-direction: column;
    font-size: 12px;
    color: var(--secondary-text-color);
  }
`;
const KIND = { work: "Arbeit", einsatz: "Einsatz" } as const;
const BAD_TIME = "Bitte die Uhrzeit als HH:MM eingeben.";
export const button = (
  action: string,
  label: string,
  click: () => unknown,
  cls = "",
) =>
  html`<button class=${cls} data-action=${action} @click=${click}>
    ${label}
  </button>`;
export const field = (
  name: string,
  label: string,
  value: string,
  set: (value: string) => void,
  type = "time",
  cls = "",
) =>
  html`<label class=${cls}
    >${label}
    <input
      type=${type}
      data-field=${name}
      .value=${value}
      @input=${(e: Event) => set((e.target as HTMLInputElement).value)}
  /></label>`;
export abstract class ArbeitszeitWeekCard extends ArbeitszeitCard<WeekData> {
  static properties = {
    ...ArbeitszeitCard.properties,
    _editing: { state: true },
    _editError: { state: true },
    _confirmDelete: { state: true },
  };
  declare protected _editing?: Editing;
  declare protected _editError?: string;
  declare protected _confirmDelete?: string;
  protected _weekStart?: string;
  protected message() {
    return {
      type: "arbeitszeit/week",
      ...(this._weekStart && { week_start: this._weekStart }),
    };
  }
  protected busy() {
    return !!this._editing;
  }
  protected async _go(weeks: number | "today") {
    if (!this._data) return;
    this._weekStart =
      weeks === "today" ? undefined : shiftWeek(this._data.week_start, weeks);
    this._editing = undefined;
    this._confirmDelete = undefined;
    await this._load();
  }
  protected _startEdit(s: SessionView) {
    this._editing = {
      id: s.id,
      start: s.start_time,
      end: s.end_time ?? "",
      note: s.note,
    };
    this._editError = undefined;
    this._confirmDelete = undefined;
  }
  protected _setField(name: keyof Edit, value: string) {
    if (this._editing) this._editing = { ...this._editing, [name]: value };
  }
  private async _attempt(
    call: () => Promise<unknown>,
    fail: (text?: string) => void,
    done: () => void,
  ) {
    fail(undefined);
    try {
      await call();
    } catch (err) {
      fail(this._errorText(err));
      return;
    }
    done();
    await this._load();
  }
  protected async _save(session: SessionView) {
    const edit = this._editing;
    if (!edit) return;
    const fail = (text?: string) => (this._editError = text);
    if (!validTime(edit.start) || (edit.end !== "" && !validTime(edit.end)))
      return fail(BAD_TIME);
    if (edit.end === "" && !session.running)
      return fail("Bitte ein Ende eingeben.");
    const data = buildEditSession(session, edit);
    if (!data) return fail("Nichts geändert.");
    await this._attempt(
      () => this._service("edit_session", data),
      fail,
      () => (this._editing = undefined),
    );
  }
  protected async _delete(session: SessionView) {
    this._confirmDelete = undefined;
    await this._act(() =>
      this._service("delete_session", { session_id: session.id }),
    );
  }
  protected _answerBreak(brk: PendingBreak, deduct: boolean) {
    return this._act(() =>
      this.hass!.callWS({
        type: "arbeitszeit/answer_break",
        break_id: brk.id,
        deduct,
      }),
    );
  }
  protected _weekNav(week: WeekData) {
    return html`<nav class="weeknav">
      <button
        data-action="prev-week"
        aria-label="Vorige Woche"
        @click=${() => this._go(-1)}
      >
        ‹
      </button>
      <span class="label">${weekLabel(week.week_start, week.week_end)}</span>
      <button
        data-action="next-week"
        aria-label="Nächste Woche"
        @click=${() => this._go(1)}
      >
        ›
      </button>
      ${
        isCurrentWeek(week.week_start, week.today)
          ? nothing
          : button("this-week", "Heute", () => this._go("today"))
      }
    </nav>`;
  }
  protected _session(s: SessionView, breaks: boolean) {
    const edit = this._editing?.id === s.id ? this._editing : undefined;
    if (edit) {
      const set = (name: keyof Edit) => (v: string) => this._setField(name, v);
      return html`<li class="session editing" data-session=${s.id}>
        <div class="fields">
          ${field("start", "Beginn", edit.start, set("start"))}
          ${field("end", "Ende", edit.end, set("end"))}
          ${field("note", "Notiz", edit.note, set("note"), "text", "note")}
        </div>
        ${this._renderError(this._editError)}
        <div class="buttons">
          ${button("save", "Speichern", () => this._save(s), "primary")}
          ${button("cancel", "Abbrechen", () => {
            this._editing = undefined;
            this._editError = undefined;
          })}
        </div>
      </li>`;
    }
    return html`<li class="session" data-session=${s.id}>
      <span class="times">${s.start_time}–${s.end_time ?? "läuft"}</span>
      <span class="kind ${s.kind}">${KIND[s.kind]}</span>
      ${s.note ? html`<span class="meta">${s.note}</span>` : nothing}
      ${
        breaks
          ? s.breaks.map(
              (b) =>
                html`<span class="meta"
                  >Pause
                  ${b.start_time}–${b.end_time}${b.status === "deducted" ? " (abgezogen)" : ""}</span
                >`,
            )
          : nothing
      }
      <span class="buttons">
        ${
          this._confirmDelete === s.id
            ? html`${button(
                "confirm-delete",
                "Wirklich löschen",
                () => this._delete(s),
                "danger",
              )}
              ${button("cancel-delete", "Nein", () => (this._confirmDelete = undefined))}`
            : html`${button("edit", "Bearbeiten", () => this._startEdit(s))}
              ${button("delete", "Löschen", () => {
                this._confirmDelete = s.id;
                this._editing = undefined;
              })}`
        }
      </span>
    </li>`;
  }
  protected _breakQuestions(week: WeekData) {
    return week.pending_breaks.map(
      (b) =>
        html`<div class="question" data-break=${b.id}>
          <span
            >Pause ${formatDay(b.date)} ${b.start_time}–${b.end_time}
            abziehen?</span
          >
          <span class="buttons">
            ${button("deduct", "Ja, abziehen", () => this._answerBreak(b, true), "primary")}
            ${button("keep", "Nein, war Arbeit", () => this._answerBreak(b, false))}
          </span>
        </div>`,
    );
  }
}
