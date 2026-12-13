import { html, nothing, type TemplateResult } from "lit";
import { buildEditSession, padTime, validTime, type Edit } from "../logic/edit";
import { formatDay, weekLabel } from "../logic/format";
import { isCurrentWeek, shiftWeek } from "../logic/week";
import type { OpenReview, PendingBreak, SessionView, WeekData } from "../types";
import { ArbeitszeitCard } from "./base";
export interface Editing extends Edit {
  id: string;
}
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
    _correcting: { state: true },
    _correctError: { state: true },
  };
  declare protected _editing?: Editing;
  declare protected _editError?: string;
  declare protected _confirmDelete?: string;
  declare protected _correcting?: Editing;
  declare protected _correctError?: string;
  protected _weekStart?: string;
  protected correctionLabel = "Speichern";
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
  protected _review(review: OpenReview, decision: "confirm" | "reject") {
    return this._act(() =>
      this._service("review_shadow", { session_id: review.id, decision }),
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
  private _setCorrection(name: "start" | "end", value: string) {
    if (this._correcting)
      this._correcting = { ...this._correcting, [name]: value };
  }
  private async _saveCorrection(review: OpenReview) {
    const fix = this._correcting;
    if (!fix) return;
    const fail = (text?: string) => (this._correctError = text);
    if (!validTime(fix.start) || !validTime(fix.end)) return fail(BAD_TIME);
    await this._attempt(
      () =>
        this._service("review_shadow", {
          session_id: review.id,
          decision: "correct",
          start: `${review.date} ${padTime(fix.start)}:00`,
          end: `${review.end_date} ${padTime(fix.end)}:00`,
        }),
      fail,
      () => (this._correcting = undefined),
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
  private _correction(review: OpenReview, fix: Editing) {
    const set = (name: "start" | "end") => (v: string) =>
      this._setCorrection(name, v);
    return html`<div class="fields">
        ${field("start", "Beginn", fix.start, set("start"))}
        ${field("end", "Ende", fix.end, set("end"))}
      </div>
      ${this._renderError(this._correctError)}
      <span class="buttons">
        ${button(
          "save-correction",
          this.correctionLabel,
          () => this._saveCorrection(review),
          "primary",
        )}
        ${button("cancel-correction", "Abbrechen", () => {
          this._correcting = undefined;
          this._correctError = undefined;
        })}
      </span>`;
  }
  protected _questions(
    week: WeekData,
    extra: (review: OpenReview) => TemplateResult | typeof nothing = () =>
      nothing,
  ) {
    return html`${week.open_reviews.map(
      (r) =>
        html`<div class="question" data-review=${r.id}>
          <span>${r.text}</span>
          ${
            this._correcting?.id === r.id
              ? this._correction(r, this._correcting)
              : html`<span class="buttons">
                  ${button("confirm", "Stimmt", () => this._review(r, "confirm"), "primary")}
                  ${button("reject", "Stimmt nicht", () => this._review(r, "reject"))}
                  ${button("correct", "Korrigieren", () => {
                    this._correcting = {
                      id: r.id,
                      start: r.start_time,
                      end: r.end_time,
                      note: "",
                    };
                    this._correctError = undefined;
                    this._editing = undefined;
                  })}
                  ${extra(r)}
                </span>`
          }
        </div>`,
    )}
    ${week.pending_breaks.map(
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
    )}`;
  }
}
