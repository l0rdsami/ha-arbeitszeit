import { defineElement } from "../boot";
import { html, nothing } from "lit";
import { hourMinutes } from "../logic/edit";
import { formatDay, formatHours } from "../logic/format";
import type { Booking, WeekTotal } from "../types";
import { FormElement, button, entryList, errorBox, hoursField } from "./form";
interface Field {
  week: string;
  name: string;
  recorded: number | null;
  booked: number | null;
  value: string;
  entries?: string[];
  typed?: boolean;
}
interface Clash {
  date: string;
  stored: number | null;
}
const minutesOf = (hours: number | null) =>
  hours === null ? null : Math.round(hours * 60);
const textOf = (hours: number | null) =>
  hours === null ? "" : formatHours(hours);
const named = (minutes: number | null) =>
  minutes === null ? "keine Buchung" : formatHours(minutes / 60);
const field = (name: string, total: WeekTotal): Field => ({
  week: total.week_start,
  name,
  recorded: total.recorded_h,
  booked: total.booked_h,
  value: textOf(total.booked_h),
  entries: total.entries,
});
export class WeekBooking extends FormElement {
  static properties = {
    ...FormElement.properties,
    booking: { attribute: false },
    _fields: { state: true },
    _clashes: { state: true },
  };
  declare booking: Booking;
  declare private _fields: Field[];
  declare private _clashes: Clash[];
  private _typed = false;
  private _keep = false;
  constructor() {
    super();
    this._fields = [];
    this._clashes = [];
  }
  get dirty() {
    return this._typed;
  }
  willUpdate(changed: Map<string, unknown>) {
    const week = this._fields[0]?.week;
    const other = week && week !== this.booking.week_start;
    if (!changed.has("booking") || (other && this._typed)) return;
    const { before } = this.booking;
    const fresh = [
      field("Woche", this.booking),
      ...(before ? [field("Vorwoche", before)] : []),
    ].map((next) => {
      const old = this._fields.find((f) => f.week === next.week);
      const { recorded, entries } = next;
      return old?.typed ? { ...old, recorded, entries } : next;
    });
    const gone = this._fields
      .filter((f) => f.typed && !fresh.some((next) => next.week === f.week))
      .map((f) => ({ ...f, recorded: null, entries: undefined }));
    this._fields = [...fresh, ...gone];
  }
  private _update(week: string, change: Partial<Field>) {
    this._fields = this._fields.map((f) =>
      f.week === week ? { ...f, ...change } : f,
    );
  }
  private async _save() {
    const weeks: { date: string; hours: string; shown: number | null }[] = [];
    for (const f of this._fields) {
      const hours = f.value.trim();
      if (hours === textOf(f.booked)) continue;
      const minutes = hours === "" ? 0 : hourMinutes(hours);
      if (minutes === null || minutes < 0 || minutes > 168 * 60)
        return (this._error = `${f.name}: „${hours}“ ist keine gültige Stundenangabe (z. B. 28:15 oder 28,25, höchstens 168:00).`);
      weeks.push({ date: f.week, hours, shown: minutesOf(f.booked) });
    }
    if (!weeks.length) return this.emit("az-done", "");
    let answer: { conflicts?: Clash[] } = {};
    const saved = await this.send(async () => {
      answer = await this.hass!.callWS({
        type: "arbeitszeit/save_weeks",
        weeks,
      });
    });
    this._keep = false;
    if (!saved) return this.emit("az-changed");
    if (answer.conflicts?.length) this._clashes = answer.conflicts;
    else this.emit("az-done", "Gespeichert");
  }
  private async _resolve(clash: Clash, mine: boolean) {
    const booked = clash.stored === null ? null : clash.stored / 60;
    this._update(
      clash.date,
      mine ? { booked } : { booked, value: textOf(booked) },
    );
    this._clashes = this._clashes.filter((c) => c !== clash);
    if (!mine) this.emit("az-changed");
    this._keep ||= mine;
    if (this._clashes.length)
      return this.focusOn(`[data-conflict="${this._clashes[0].date}"]`);
    if (!this._keep) return this.focusOn("[data-action=save]");
    await this._save();
  }
  private _renderClash(clash: Clash) {
    const typed = this._fields.find((f) => f.week === clash.date)!.value.trim();
    const mine = typed === "" ? null : hourMinutes(typed);
    const stored = named(clash.stored);
    return html`<div
      class="conflict"
      role="alert"
      tabindex="-1"
      data-conflict=${clash.date}
    >
      <p>
        Die Buchung der Woche ab ${formatDay(clash.date)} wurde inzwischen auf
        ${stored} geändert.
      </p>
      <div class="actions">
        ${button("keep-mine", `Meinen Wert speichern (${named(mine)})`, () => this._resolve(clash, true), "primary")}
        ${button("take-stored", `${stored} übernehmen`, () => this._resolve(clash, false))}
      </div>
    </div>`;
  }
  private _fill(f: Field) {
    this._typed = true;
    this.dispatchEvent(new Event("input"));
    this._update(f.week, { value: formatHours(f.recorded!), typed: true });
  }
  private _renderField(f: Field) {
    const recorded = minutesOf(f.recorded);
    return html`<div class="line booking" data-booking=${f.week}>
      <span class="name">${f.name} ab ${formatDay(f.week)}</span>
      <span class="meta"
        >${f.recorded === null ? nothing : `erfasst ${formatHours(f.recorded)}\u00a0h`}${
          f.booked === null
            ? nothing
            : ` · gebucht ${formatHours(f.booked)}\u00a0h (leer = entfernen)`
        }</span
      >
      ${
        recorded && recorded !== minutesOf(f.booked)
          ? button(
              "take-recorded",
              `${formatHours(f.recorded!)} übernehmen`,
              () => this._fill(f),
            )
          : nothing
      }
      ${hoursField(
        `hours-${f.week}`,
        "Gebucht",
        f.value,
        (value) => {
          this._typed = true;
          this._update(f.week, { value, typed: true });
        },
        {
          aria: `Gebucht in der Woche ab ${formatDay(f.week)}`,
          placeholder: "z. B. 28:15",
        },
      )}
      ${entryList(f.entries)}
    </div>`;
  }
  render() {
    return html`<form
      class="editor"
      aria-label="Woche buchen"
      @submit=${(e: Event) => {
        e.preventDefault();
        void this._save();
      }}
    >
      ${this._fields.map((f) => this._renderField(f))} ${errorBox(this._error)}
      ${this._clashes.map((c) => this._renderClash(c))}
      <div class="actions">
        <button type="submit" class="primary" data-action="save">
          Speichern
        </button>
        ${button("cancel", "Abbrechen", () => this.emit("az-done"))}
      </div>
    </form>`;
  }
}
defineElement("arbeitszeit-week-booking", WeekBooking);
