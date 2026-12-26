import { defineElement } from "../boot";
import { html, nothing } from "lit";
import { endDate, parseTime, duration } from "../logic/edit";
import {
  formatDay,
  formatHours,
  hoursUnit,
  weekdayName,
} from "../logic/format";
import type { AbsenceRange, DayView } from "../types";
import { ABSENCE } from "./labels";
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
const KINDS = {
  work: "Arbeit",
  einsatz: "Einsatz",
  office: "Bürozeit",
  absence: "Abwesenheit oder Bürotag",
  booking: "Gebuchte Stunden",
} as const;
type Kind = keyof typeof KINDS;
interface Entry {
  start?: string;
  end?: string;
  note?: string;
  kind?: string;
  until?: string;
  force?: boolean;
  hours?: string;
}
export class DayEntry extends FormElement {
  static properties = {
    ...FormElement.properties,
    day: { attribute: false },
    today: { attribute: false },
    _replacing: { state: true },
    _open: { state: true },
    _kind: { state: true },
    _entry: { state: true },
    _removing: { state: true },
    _ranging: { state: true },
  };
  declare day: DayView;
  declare today: string;
  declare private _replacing: boolean;
  declare private _open: boolean;
  declare private _kind?: Kind;
  declare private _entry: Entry;
  declare private _removing: boolean;
  declare private _ranging: boolean;
  constructor() {
    super();
    this._open = false;
    this._entry = {};
    this._removing = false;
    this._ranging = false;
    this._replacing = false;
  }
  get dirty() {
    return Object.keys(this._entry).length > 0;
  }
  private async _ask(removing: boolean) {
    this._removing = removing;
    await this.focusOn(
      `[data-action=${removing ? "cancel-remove" : "remove"}]`,
    );
  }
  private async _askRange(ranging: boolean) {
    this._ranging = ranging;
    await this.focusOn(
      `[data-action=${ranging ? "cancel-remove-range" : "remove-range"}]`,
    );
  }
  private _set(change: Entry) {
    this._entry = { ...this._entry, ...change };
    this._replacing = false;
  }
  private _choose(kind?: Kind) {
    this._kind = kind;
    this._entry = {};
    this._removing = false;
    this._ranging = false;
    this._replacing = false;
    this._error = undefined;
  }
  private async _submit(
    service: string,
    data: Record<string, unknown>,
    message: string,
  ) {
    if (!(await this.send(() => this.service(service, data)))) return;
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
    return this._submit(
      "add_session",
      {
        date,
        start,
        end,
        kind,
        ...(last !== date && { end_date: last }),
        ...(note && { note }),
      },
      "Gespeichert",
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
  private _saveBooking() {
    return this._submit(
      "set_booking",
      {
        date: this.day.date,
        hours: this._hours(),
        note: this._entry.note ?? this.day.booked_note ?? "",
      },
      "Gespeichert",
    );
  }
  private _foreign() {
    const absence = this.day.absence;
    return absence === "buerotag" ? null : absence;
  }
  private _saveOffice(replaces?: string) {
    if (!replaces && this._foreign()) return this._askReplace(true);
    return this._submit(
      "set_office_hours",
      {
        date: this.day.date,
        hours: this._officeHours(),
        ...(replaces && { replaces }),
      },
      "Gespeichert",
    );
  }
  willUpdate(changed: Map<string, unknown>) {
    const before = changed.get("day") as DayView | undefined;
    if (before && before.absence !== this.day.absence) this._error = undefined;
  }
  private async _askReplace(replacing: boolean) {
    this._replacing = replacing;
    await this.focusOn(
      `[data-action=${replacing ? "cancel-replace" : "save"}]`,
    );
  }
  private _officeHours() {
    const stored = this.day.office_h;
    return this._entry.hours ?? (stored === null ? "" : formatHours(stored));
  }
  private _renderOfficeLine() {
    if (this.day.absence !== "buerotag") return nothing;
    const stored = this.day.office_h;
    return html`<div class="line" data-office>
      <span
        >${
          stored === null
            ? "Bürotag, zählt nicht: Bürozeit fehlt"
            : `Bürozeit ${hoursUnit(stored)}`
        }</span
      >
      ${button(
        "office",
        stored === null ? "Bürozeit eintragen" : "Ändern",
        () => {
          this._open = true;
          this._choose("office");
        },
      )}
    </div>`;
  }
  private _renderOfficeFields() {
    const stored = this.day.office_h;
    return html`${
        stored === null
          ? nothing
          : this._renderRemove(
              `Bürozeit: ${formatHours(stored)}`,
              "delete_office_hours",
            )
      }
      <div class="fields">
        ${hoursField("office", "Stunden im Büro (netto)", this._officeHours(), (hours) => this._set({ hours }), { placeholder: "7:30" })}
      </div>
      ${
        this._replacing && this._foreign()
          ? this._renderReplace(this._foreign()!)
          : nothing
      }`;
  }
  private _renderReplace(absence: string) {
    return html`<div class="line" data-replace>
      <span>${ABSENCE[absence] ?? absence} ersetzen?</span>
      <span class="end">
        ${button("confirm-replace", "Ersetzen", () => this._saveOffice(absence), "danger")}
        ${button("cancel-replace", "Nein", () => this._askReplace(false))}
      </span>
    </div>`;
  }
  private _hours() {
    const booked = this.day.booked_h;
    return this._entry.hours ?? (booked === null ? "" : formatHours(booked));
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
      ${
        hours === null
          ? nothing
          : html`<p class="meta" data-duration>Dauer ${hours} h</p>`
      }`;
  }
  private _renderRemove(
    current: string,
    service: string,
    range?: AbsenceRange | null,
  ) {
    const data = { date: this.day.date };
    const whole = { ...data, whole_range: true };
    const single = this._removing
      ? html`${button("confirm-remove", "Wirklich entfernen", () => this._submit(service, data, "Entfernt"), "danger")}
        ${button("cancel-remove", "Nein", () => this._ask(false))}`
      : button("remove", "Entfernen", () => this._ask(true), "danger-text");
    return html`<div class="line">
        <span>${current}</span>
        <span class="end">
          ${single}
          ${
            range && !this._removing && !this._ranging
              ? button(
                  "remove-range",
                  "Ganzen Zeitraum entfernen",
                  () => this._askRange(true),
                  "danger-text",
                )
              : nothing
          }
        </span>
      </div>
      ${
        range && this._ranging
          ? html`<div class="line" data-remove-range>
              <span
                >${range.days} Tage vom ${formatDay(range.first)} bis
                ${formatDay(range.last)} entfernen?</span
              >
              <span class="end">
                ${button("confirm-remove-range", "Wirklich entfernen", () => this._submit(service, whole, "Entfernt"), "danger")}
                ${button("cancel-remove-range", "Nein", () => this._askRange(false))}
              </span>
            </div>`
          : nothing
      }`;
  }
  private _renderAbsenceFields() {
    const absence = this.day.absence;
    return html`${
        absence
          ? this._renderRemove(
              `Eingetragen: ${ABSENCE[absence] ?? absence}`,
              "delete_absence",
              this.day.absence_range,
            )
          : nothing
      }
      <div class="fields">
        <label class="field"
          >Art
          <select
            data-field="kind"
            @change=${(e: Event) =>
              this._set({ kind: (e.target as HTMLSelectElement).value })}
          >
            ${Object.entries(ABSENCE).map(
              ([value, label]) =>
                html`<option
                  value=${value}
                  ?selected=${value === (this._entry.kind ?? "urlaub")}
                >
                  ${label}
                </option>`,
            )}
          </select></label
        >
        ${textField("until", "Bis", this._entry.until ?? this.day.date, (until) => this._set({ until }), { type: "date" })}
        ${textField("note", "Notiz", this._entry.note ?? "", (note) => this._set({ note }), { cls: "grow" })}
      </div>
      ${checkField("force", "Trotzdem eintragen", this._entry.force ?? false, (force) => this._set({ force }))}`;
  }
  private _renderBookingFields() {
    const booked = this.day.booked_h;
    return html`${
        booked === null
          ? nothing
          : this._renderRemove(
              `Gebucht: ${formatHours(booked)}`,
              "delete_booking",
            )
      }
      <div class="fields">
        ${hoursField("hours", "Stunden", this._hours(), (hours) => this._set({ hours }), { placeholder: "7:00", max: 24 })}
        ${textField("note", "Notiz", this._entry.note ?? this.day.booked_note ?? "", (note) => this._set({ note }), { cls: "grow" })}
      </div>`;
  }
  private _renderForm(kind: Kind) {
    const save = () => {
      if (kind === "absence") return this._saveAbsence();
      if (kind === "booking") return this._saveBooking();
      if (kind === "office") return this._saveOffice();
      return this._saveSession(kind);
    };
    return html`<form
      class="editor"
      aria-label="${KINDS[kind]} für ${weekdayName(this.day.date)}"
      @submit=${(e: Event) => {
        e.preventDefault();
        void save();
      }}
    >
      ${
        kind === "absence"
          ? this._renderAbsenceFields()
          : kind === "booking"
            ? this._renderBookingFields()
            : kind === "office"
              ? this._renderOfficeFields()
              : this._renderSessionFields()
      }
      ${errorBox(this._error)}
      <div class="actions">
        <button type="submit" class="primary" data-action="save">
          Speichern
        </button>
        ${button("cancel", "Abbrechen", () => this._leave())}
      </div>
    </form>`;
  }
  render() {
    return html`${this._renderOfficeLine()}<button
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
              ${Object.entries(KINDS)
                .filter(
                  ([kind]) => kind !== "office" || this.day.date <= this.today,
                )
                .map(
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
