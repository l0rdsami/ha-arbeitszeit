import { property, state } from "lit/decorators.js";
import { defineElement } from "../boot";
import { html, nothing } from "lit";
import { endDate, parseTime, duration } from "../logic/edit";
import { formatDay, weekdayName } from "../logic/format";
import type { AbsenceRange, DayView } from "../types";
import { ABSENCE } from "./labels";
import {
  BAD_TIME,
  FormElement,
  button,
  checkField,
  confirmButtons,
  durationLine,
  selectField,
  textField,
  timeField,
  longTime,
} from "./form";
const KINDS = {
  work: "Arbeit",
  einsatz: "Einsatz",
  absence: "Abwesenheit oder Bürotag",
} as const;
type Kind = keyof typeof KINDS;
interface Entry {
  start?: string;
  end?: string;
  note?: string;
  kind?: string;
  until?: string;
  force?: boolean;
}
export class DayEntry extends FormElement {
  @property({ attribute: false }) day!: DayView;
  @property({ attribute: false }) today!: string;
  @state() private _open = false;
  @state() private _kind?: Kind;
  @state() private _entry: Entry = {};
  @state() private _asking: { remove?: boolean; "remove-range"?: boolean } = {};
  @state() private _conflicted = false;
  get dirty() {
    return Object.keys(this._entry).length > 0;
  }
  private async _ask(what: keyof typeof this._asking, asking: boolean) {
    this._asking = { ...this._asking, [what]: asking };
    await this.focusOn(`[data-action=${asking ? "cancel-" : ""}${what}]`);
  }
  private _set(change: Entry) {
    this._entry = { ...this._entry, ...change };
  }
  private _choose(kind?: Kind) {
    this._kind = kind;
    this._entry = {};
    this._asking = {};
    this._error = undefined;
    this._question = undefined;
    this._conflicted = false;
  }
  private async _submit(
    service: string,
    data: Record<string, unknown>,
    message: string,
  ) {
    if (!(await this.send(() => this.service(service, data)))) {
      this._conflicted ||= /^absence_(exists|session_conflict)$/.test(
        this._errorKey ?? "",
      );
      return;
    }
    this._open = false;
    void this._leave();
    this.emit("az-done", message);
  }
  private async _leave() {
    this._choose();
    await this.focusOn("[data-action=add]");
  }
  private _saveSession(kind: "work" | "einsatz") {
    const start = parseTime(this._entry.start ?? "");
    const end = parseTime(this._entry.end ?? "");
    if (!start || !end) return (this._error = BAD_TIME);
    const date = this.day.date;
    const last = endDate(date, start, end);
    const note = this._entry.note;
    const data = {
      date,
      start,
      end,
      kind,
      ...(last !== date && { end_date: last }),
      ...(note && { note }),
    };
    const long =
      kind === "work"
        ? longTime(duration(last === date ? 0 : 1, start, end))
        : null;
    const query = {
      kind,
      start: `${date} ${start}:00`,
      end: `${last} ${end}:00`,
    };
    return this.guard(long, query, () =>
      this._submit("add_session", data, "Gespeichert"),
    );
  }
  private _saveAbsence() {
    const { kind = "urlaub", until, note, force } = this._entry;
    return this._submit(
      "add_absence",
      {
        start_date: this.day.date,
        end_date: until || this.day.date,
        kind,
        ...(note && { note }),
        ...(force && { force }),
      },
      "Gespeichert",
    );
  }
  private _renderSessionFields() {
    const start = parseTime(this._entry.start ?? "");
    const end = parseTime(this._entry.end ?? "");
    const hours = duration(
      start && end && end < start ? 1 : 0,
      start ?? "",
      end ?? "",
    );
    return html`<div class="fields">
        ${timeField("start", "Beginn", this._entry.start ?? "", (value) => this._set({ start: value }))}
        ${timeField("end", "Ende", this._entry.end ?? "", (value) => this._set({ end: value }))}
        ${textField("note", "Notiz", this._entry.note ?? "", (note) => this._set({ note }), { cls: "grow" })}
      </div>
      ${
        start && end && end < start
          ? html`<p class="meta">Ende am Folgetag</p>`
          : nothing
      }
      ${durationLine(hours)}`;
  }
  private _renderRemove(absence: string, range: AbsenceRange | null) {
    const data = { date: this.day.date };
    const ask = (what: "remove" | "remove-range", label: string) =>
      button(what, label, () => this._ask(what, true), "danger-text");
    const sure = (what: "remove" | "remove-range", extra = {}) =>
      confirmButtons(
        what,
        "Wirklich entfernen",
        () => this._submit("delete_absence", { ...data, ...extra }, "Entfernt"),
        () => this._ask(what, false),
      );
    const { remove, "remove-range": whole } = this._asking;
    return html`<div class="line">
        <span>${`Eingetragen: ${ABSENCE[absence] ?? absence}`}</span>
        <span class="end">
          ${remove ? sure("remove") : ask("remove", "Entfernen")}
          ${
            range && !remove && !whole
              ? ask("remove-range", "Ganzen Zeitraum entfernen")
              : nothing
          }
        </span>
      </div>
      ${
        range && whole
          ? html`<div class="line" data-remove-range>
              <span
                >${range.days} Tage vom ${formatDay(range.first)} bis
                ${formatDay(range.last)} entfernen?</span
              >
              <span class="end">
                ${sure("remove-range", { whole_range: true })}
              </span>
            </div>`
          : nothing
      }`;
  }
  private _renderAbsenceFields() {
    const { absence, absence_range } = this.day;
    const kind = this._entry.kind ?? "urlaub";
    return html`${absence ? this._renderRemove(absence, absence_range) : nothing}
      <div class="fields">
        ${selectField("kind", "Art", ABSENCE, kind, (kind) => this._set({ kind }))}
        ${textField("until", "Bis", this._entry.until ?? this.day.date, (until) => this._set({ until }), { type: "date" })}
        ${textField("note", "Notiz", this._entry.note ?? "", (note) => this._set({ note }), { cls: "grow" })}
      </div>
      ${this._conflicted ? checkField("force", "Trotzdem eintragen", this._entry.force ?? false, (force) => this._set({ force })) : nothing}`;
  }
  private _renderForm(kind: Kind) {
    return this.renderForm(
      () =>
        kind === "absence" ? this._saveAbsence() : this._saveSession(kind),
      () => this._leave(),
      kind === "absence"
        ? this._renderAbsenceFields()
        : this._renderSessionFields(),
      { label: `${KINDS[kind]} für ${weekdayName(this.day.date)}` },
    );
  }
  render() {
    return html`<button
        type="button"
        class="add"
        data-action="add"
        aria-expanded=${this._open}
        @click=${() => {
          this._open = !this._open;
          this._choose();
        }}
      >
        <span aria-hidden="true">+</span> Für ${weekdayName(this.day.date)}
        eintragen
      </button>
      ${
        this._open
          ? html`<div class="actions">
              ${Object.entries(KINDS).map(
                ([kind, label]) =>
                  html`<button
                    type="button"
                    data-action="add-${kind}"
                    aria-pressed=${this._kind === kind}
                    @click=${() => this._choose(kind as Kind)}
                  >
                    ${label}
                  </button>`,
              )}
            </div>`
          : nothing
      }
      ${this._kind ? this._renderForm(this._kind) : nothing}`;
  }
}
defineElement("arbeitszeit-day-entry", DayEntry);
