import { html } from "lit";
import { hourMinutes } from "../logic/edit";
import {
  formatDay,
  formatHours,
  weekdayIndex,
  weekdayName,
  weekdayShort,
} from "../logic/format";
import type { WeekData } from "../types";
import { FormElement, button, errorBox, hoursField } from "./form";
interface Row {
  date: string;
  recorded: number;
  booked: number | null;
  earlier: boolean;
  buerotag: boolean;
}
interface Clash {
  date: string;
  stored: number | null;
  mine: string;
}
const minutesOf = (row: Row) =>
  row.booked === null ? null : Math.round(row.booked * 60);
const shownText = (row: Row) =>
  row.booked === null ? "" : formatHours(row.booked);
const mineText = (text: string) => {
  const minutes = text === "" ? null : hourMinutes(text);
  return minutes === null ? text || "keine Buchung" : formatHours(minutes / 60);
};
const storedText = (minutes: number | null) =>
  minutes === null ? "keine Buchung" : formatHours(minutes / 60);
export class WeekBooking extends FormElement {
  static properties = {
    ...FormElement.properties,
    week: { attribute: false },
    _fields: { state: true },
    _clashes: { state: true },
  };
  declare week: WeekData;
  declare private _fields: Record<string, string>;
  declare private _clashes: Clash[];
  private _shown: Record<string, number | null> = {};
  constructor() {
    super();
    this._fields = {};
    this._clashes = [];
  }
  get dirty() {
    return Object.keys(this._fields).length > 0;
  }
  private _known: Record<string, Row> = {};
  private _rows(): Row[] {
    const rows = this._current();
    for (const row of rows) this._known[row.date] = row;
    const gone = Object.keys(this._fields)
      .filter((date) => !rows.some((row) => row.date === date))
      .map((date) => this._known[date]);
    return [...rows, ...gone].sort((a, b) => (a.date < b.date ? -1 : 1));
  }
  private _current(): Row[] {
    const earlier = this.week.unbooked_before.map((d) => ({
      date: d.date,
      recorded: d.recorded_h,
      booked: null,
      earlier: true,
      buerotag: d.buerotag,
    }));
    const days = this.week.days
      .filter((d) => d.recorded_h > 0 || d.booked_h !== null)
      .map((d) => ({
        date: d.date,
        recorded: d.recorded_h,
        booked: d.booked_h,
        earlier: false,
        buerotag: d.absence === "buerotag",
      }));
    return [...earlier, ...days];
  }
  private _value(row: Row) {
    return this._fields[row.date] ?? shownText(row);
  }
  private _set(row: Row, value: string) {
    if (!(row.date in this._shown)) this._shown[row.date] = minutesOf(row);
    this._fields = { ...this._fields, [row.date]: value };
  }
  private _take() {
    for (const row of this._rows())
      if (row.date < this.week.today && this._value(row).trim() === "")
        this._set(row, formatHours(row.recorded));
  }
  private _changes() {
    return this._rows().filter((row) => {
      const typed = this._fields[row.date];
      return typed !== undefined && typed.trim() !== shownText(row);
    });
  }
  private async _save() {
    const items: { date: string; hours: string; shown: number | null }[] = [];
    for (const row of this._changes()) {
      const hours = this._fields[row.date].trim();
      const minutes = hours === "" ? 0 : hourMinutes(hours);
      if (minutes === null || minutes < 0 || minutes > 1440)
        return (this._error = `${weekdayName(row.date)}: „${hours}“ ist keine gültige Stundenangabe (z. B. 7:30 oder 7,5, höchstens 24:00).`);
      const shown = this._shown[row.date] ?? minutesOf(row);
      items.push({ date: row.date, hours, shown });
    }
    if (!items.length) return (this._error = "Nichts geändert.");
    let answer: { conflicts?: { date: string; stored: number | null }[] } = {};
    const saved = await this.send(async () => {
      answer = await this.hass!.callWS({
        type: "arbeitszeit/save_bookings",
        bookings: items,
      });
    });
    if (!saved) return this.emit("az-changed");
    if (answer.conflicts?.length)
      this._clashes = answer.conflicts.map((c) => ({
        ...c,
        mine: (this._fields[c.date] ?? "").trim(),
      }));
    else this.emit("az-done", "Gespeichert");
  }
  private async _resolve(clash: Clash, mine: boolean) {
    this._shown[clash.date] = clash.stored;
    this._clashes = this._clashes.filter((c) => c !== clash);
    if (!mine) {
      const fields = { ...this._fields };
      delete fields[clash.date];
      this._fields = fields;
      this.emit("az-changed");
    }
    if (mine && !this._clashes.length) await this._save();
  }
  private _renderClash(clash: Clash) {
    const stored = storedText(clash.stored);
    return html`<div class="conflict" role="alert" data-conflict=${clash.date}>
      <p>
        Die Buchung für ${weekdayName(clash.date)} wurde inzwischen auf
        ${stored} geändert.
      </p>
      <div class="actions">
        ${button("keep-mine", `Meinen Wert speichern (${mineText(clash.mine)})`, () => this._resolve(clash, true), "primary")}
        ${button("take-stored", `${stored} übernehmen`, () => this._resolve(clash, false))}
      </div>
    </div>`;
  }
  private _renderRow(row: Row) {
    const what = row.buerotag ? "Bürotag, Homeoffice" : "erfasst";
    return html`<div class="line booking" data-booking=${row.date}>
      <span class="name"
        >${weekdayShort(weekdayIndex(row.date))} ${formatDay(row.date)}</span
      >
      <span class="meta"
        >${row.earlier ? "Vorwoche · " : ""}${what}
        ${formatHours(row.recorded)}&nbsp;h</span
      >
      ${hoursField(`hours-${row.date}`, "Gebucht", this._value(row), (value) => this._set(row, value), { placeholder: "7:00", aria: `Gebucht für ${weekdayName(row.date)}, ${formatDay(row.date)}` })}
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
      ${this._rows().map((row) => this._renderRow(row))}
      <div class="actions">
        ${button("take-recorded", "Erfasste Stunden übernehmen", () => this._take())}
      </div>
      ${errorBox(this._error)} ${this._clashes.map((c) => this._renderClash(c))}
      <div class="actions">
        <button type="submit" class="primary" data-action="save">
          Speichern
        </button>
        ${button("cancel", "Abbrechen", () => this.emit("az-done"))}
      </div>
    </form>`;
  }
}
if (!customElements.get("arbeitszeit-week-booking"))
  customElements.define("arbeitszeit-week-booking", WeekBooking);
