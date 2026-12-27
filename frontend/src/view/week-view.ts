import { html, nothing } from "lit";
import { repeat } from "lit/directives/repeat.js";
import { ArbeitszeitCard, cardStyles } from "../cards/base";
import {
  einsatzLine,
  formatDay,
  formatHours,
  hoursUnit,
  rangeLabel,
  weekdayName,
} from "../logic/format";
import { axisFor, percent, type Span } from "../logic/timeline";
import { addDays, daysBetween, isCurrentWeek, shiftWeek } from "../logic/week";
import type { DayView, SessionView, WeekData } from "../types";
import "./day-entry";
import { dayRow, openBreak } from "./day-row";
import { button, entryList, markNext, type FormElement } from "./form";
import { DELETED, KIND } from "./labels";
import "./session-editor";
import { viewStyles } from "./styles";
import "./week-booking";
import "./week-menu";
export abstract class ArbeitszeitView extends ArbeitszeitCard<WeekData> {
  static properties = {
    ...ArbeitszeitCard.properties,
    _openDay: { state: true },
    _openSession: { state: true },
    _menu: { state: true },
    _message: { state: true },
    _where: { state: true },
    _gone: { state: true },
    _booking: { state: true },
    _allWeeks: { state: true },
  };
  declare private _openDay?: string | null;
  declare private _openSession?: string;
  declare private _menu: boolean;
  declare private _message: string;
  declare private _where: "top" | "day";
  declare private _gone: boolean;
  declare private _booking: boolean;
  declare private _allWeeks: boolean;
  private _csv?: string;
  protected readonly keepsData = true;
  private _weekStart?: string;
  private _target?: { start: string; day?: string } | { offset: number };
  private _wanted?: string;
  private _wantsBooking = false;
  private _reveal = false;
  constructor() {
    super();
    this._message = "";
    this._where = "day";
    this._gone = false;
    this._menu = false;
    this._booking = false;
    this._allWeeks = false;
    this._readLinks();
  }
  connectedCallback() {
    super.connectedCallback();
    window.addEventListener("location-changed", this._readLinks);
  }
  disconnectedCallback() {
    super.disconnectedCallback();
    window.removeEventListener("location-changed", this._readLinks);
  }
  private _readLinks = () => {
    if (this.localName !== "arbeitszeit-panel") return;
    const params = new URLSearchParams(location.search);
    const csv = params.get("csv") ?? "";
    const book = params.get("book") === "1";
    const month = /^\d{4}-(0[1-9]|1[0-2])$/.test(csv);
    if (month) {
      this._csv = csv;
      this._menu = true;
    }
    if (book) this._openBooking();
    if (!month && !book) return;
    params.delete("csv");
    params.delete("book");
    const query = params.toString();
    history.replaceState(
      history.state,
      "",
      `${location.pathname}${query ? `?${query}` : ""}${location.hash}`,
    );
  };
  private _openBooking() {
    const week = this._data;
    const away = week && !isCurrentWeek(week.week_start, week.today);
    if (away && this._typing()) return;
    this._booking = !away;
    this._wantsBooking = this._reveal = true;
    if (away || this._target) void this._go("today");
  }

  private _form(tag: string) {
    return this.renderRoot?.querySelector<FormElement>(tag);
  }
  protected _typing() {
    const forms = this.renderRoot?.querySelectorAll<FormElement>(
      "arbeitszeit-session-editor, arbeitszeit-day-entry, arbeitszeit-week-booking",
    );
    return [...(forms ?? [])].some((form) => form.dirty);
  }
  protected message() {
    const type = "arbeitszeit/week";
    const target = this._target;
    if (!target && this._typing())
      return { type, week_start: this._data!.week_start };
    if (target && "offset" in target)
      return { type, ...(target.offset && { week_offset: target.offset }) };
    const start = target ? target.start : this._weekStart;
    return { type, ...(start && { week_start: start }) };
  }

  protected accepts(week: WeekData) {
    const target = this._target;
    if (
      !target &&
      this._typing() &&
      week.week_start !== this._data!.week_start
    ) {
      void this._load();
      return false;
    }
    if (target)
      this._weekStart =
        "offset" in target && !target.offset ? undefined : week.week_start;
    if (target && "start" in target) this._wanted = target.day;
    this._target = undefined;
    return true;
  }

  protected failed() {
    this._target = undefined;
  }
  willUpdate(changed: Map<string, unknown>) {
    super.willUpdate(changed);
    const week = this._data;
    const before = changed.get("_data") as WeekData | undefined;
    if (before && week && before.week_start !== week.week_start) {
      this._openDay = undefined;
      if (!this._form("arbeitszeit-week-booking")?.dirty)
        this._booking =
          this._wantsBooking && isCurrentWeek(week.week_start, week.today);
      this._wantsBooking = false;
      this._show();
    }
    if (changed.has("_data") && week && this._openDay === undefined) {
      const has = (date?: string) => week.days.some((d) => d.date === date);
      const wanted = has(this._wanted) ? this._wanted : undefined;
      this._wanted = undefined;
      this._openDay = wanted ?? (has(week.today) ? week.today : null);
      if (wanted) void this._focusDay(wanted);
    }
    if (changed.has("_data") && week && this._openSession) {
      const day = week.days.find((d) => d.date === this._openDay);
      if (!day?.sessions.some((s) => s.id === this._openSession)) {
        const typing = this.renderRoot
          .querySelector("arbeitszeit-session-editor")
          ?.contains((this.renderRoot as ShadowRoot).activeElement);
        this._openSession = undefined;
        this._gone = true;
        if (typing)
          void this.updateComplete.then(() =>
            this.renderRoot
              .querySelector<HTMLElement>(`[data-day="${this._openDay}"]`)
              ?.focus(),
          );
      }
    }
  }
  updated() {
    markNext(this.renderRoot);
    if (!this._reveal) return;
    const form = this._form("arbeitszeit-week-booking");
    if (!form) return;
    this._reveal = false;
    void form.updateComplete.then(() => {
      const field = form.querySelector("input");
      field?.scrollIntoView?.({ block: "center" });
      field?.focus();
    });
  }
  private _typed = () => {
    this._message = "";
    if (!this._target) return;
    this._target = undefined;
    void this._load();
  };

  private _next(weeks: number | "today") {
    if (weeks === "today") return { offset: 0 };
    const target = this._target;
    if (target && "offset" in target) return { offset: target.offset + weeks };
    const from = target?.start ?? this._data!.week_start;
    return { start: shiftWeek(from, weeks) };
  }

  private _show(session?: string) {
    this._openSession = session;
    this._message = "";
    this._gone = false;
  }
  private async _go(weeks: number | "today") {
    this._target = this._next(weeks);
    this._openDay = undefined;
    this._show();
    await this._load();
  }
  protected _atWeek(start?: string) {
    const week = this._data!;
    return (
      !this._target &&
      (start
        ? week.week_start === start
        : isCurrentWeek(week.week_start, week.today))
    );
  }
  protected _openCurrent() {
    return this._go("today");
  }
  protected _openDate(date: string) {
    this._target = { start: date, day: date };
    this._openDay = undefined;
    this._show();
    return this._load();
  }
  protected async _openWeek(monday: string, book = true) {
    if (monday !== this._data!.week_start) {
      this._target = { start: monday };
      this._openDay = undefined;
      this._show();
      await this._load();
      await this.updateComplete;
    }
    if (book && this._data!.week_start === monday)
      await this._toggleBooking(true);
  }
  protected _notice(message: string) {
    this._message = message;
    this._where = "top";
  }
  protected _navExtra(): unknown {
    return nothing;
  }
  private async _focusDay(date: string) {
    await this.updateComplete;
    this.renderRoot.querySelector<HTMLElement>(`[data-day="${date}"]`)?.focus();
  }
  private _toggleDay(date: string) {
    this._openDay = this._openDay === date ? null : date;
    this._show();
  }
  private _toggleSession(id: string) {
    this._show(this._openSession === id ? undefined : id);
  }
  private _changed = (e: CustomEvent<string>, where: "top" | "day" = "day") => {
    this._message = e.detail;
    this._where = where;
    void this._load();
  };
  private async _closeSession(e: CustomEvent<string>, id: string) {
    this._openSession = undefined;
    this._message = e.detail;
    this._where = "day";
    await this.updateComplete;
    this._focusRow(id, e.detail !== DELETED);
    await this._load();
    this._gone = false;
    await this.updateComplete;
    this._focusRow(id, e.detail !== DELETED);
  }
  private _focusRow(id: string, session: boolean) {
    const row =
      session &&
      this.renderRoot.querySelector<HTMLElement>(`[data-session="${id}"]`);
    const day = `[data-day="${this._openDay}"]`;
    (row || this.renderRoot.querySelector<HTMLElement>(day))?.focus();
  }
  private _renderNav(week: WeekData) {
    return html`<nav class="weeknav">
        <button
          type="button"
          data-action="prev-week"
          aria-label="Vorige Woche"
          @click=${() => this._go(-1)}
        >
          ‹
        </button>
        <span class="label"
          >${rangeLabel(week.week_start, week.week_end, week.today)}</span
        >
        <button
          type="button"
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
        <span class="end tools">
          ${this._navExtra()}
          ${
            week.booking
              ? button("book-week", "Woche buchen", () => this._toggleBooking())
              : nothing
          }
          <button
            type="button"
            data-action="menu"
            aria-label="CSV"
            aria-expanded=${this._menu}
            @click=${() => (this._menu = !this._menu)}
          >
            ⋯
          </button>
        </span>
      </nav>
      ${
        this._menu
          ? html`<arbeitszeit-week-menu
              .hass=${this.hass}
              .csv=${this._csv}
            ></arbeitszeit-week-menu>`
          : nothing
      }`;
  }
  private async _toggleBooking(open = !this._booking) {
    this._booking = open;
    this._wantsBooking = false;
    await this.updateComplete;
    this.renderRoot
      .querySelector<HTMLElement>(
        this._booking
          ? "arbeitszeit-week-booking input"
          : "[data-action=book-week]",
      )
      ?.focus();
  }
  private _renderBooking(week: WeekData) {
    if (!this._booking || !week.booking) return nothing;
    return html`<arbeitszeit-week-booking
      .hass=${this.hass}
      .booking=${week.booking}
      @input=${this._typed}
      @change=${this._typed}
      @az-changed=${this._changed}
      @az-done=${(e: CustomEvent<string>) => {
        void this._toggleBooking(false);
        if (e.detail) this._changed(e, "top");
        else this._message = "";
      }}
    ></arbeitszeit-week-booking>`;
  }
  private _renderBooked({ booking, totals, week_end, today }: WeekData) {
    const recorded = booking?.recorded_h ?? totals.worked_h;
    if (booking && !recorded && booking.booked_h === null)
      return html`<div data-booked>Nichts zu buchen</div>`;
    let rest: unknown = "";
    if (booking) {
      const booked = booking.booked_h ?? 0;
      const open = Math.round((booking.open_h ?? recorded - booked) * 60);
      const left =
        open > 0
          ? `noch ${hoursUnit(open / 60)} zu buchen`
          : `${hoursUnit(-open / 60)} zu viel`;
      if (open)
        rest = html` · gebucht ${formatHours(booked)} ·
          <span class="whole">${left}</span>`;
      else if (week_end < today && booking.booked_h !== null)
        rest = html` · gebucht ${formatHours(booked)}
          <span role="img" aria-label="vollständig">✓</span>`;
      else rest = " · alles gebucht";
    }
    return html`<div ?data-booked=${booking !== undefined}>
      <strong>${formatHours(recorded)}</strong>&nbsp;h gearbeitet${rest}
      ${this._booking ? nothing : entryList(booking?.entries)}
    </div>`;
  }
  private _renderTotal({ week_start, today, total }: WeekData) {
    if (!total || !isCurrentWeek(week_start, today)) return nothing;
    const { booked_h: booked, worked_h: worked, until } = total;
    if (!booked && !worked) return nothing;
    const weeks = [
      ...total.open_weeks.map((w) => ({
        monday: w.week_start,
        words: `noch ${hoursUnit(w.open_h)}`,
      })),
      ...(total.over_weeks ?? []).map((w) => ({
        monday: w.week_start,
        words: `${hoursUnit(w.over_h)} zu viel`,
      })),
    ];
    const shown = this._allWeeks ? weeks : weeks.slice(0, 3);
    return html`<div class="meta booked" data-total>
        Insgesamt gebucht ${formatHours(booked)} von ${hoursUnit(worked)}
        ${until ? `(bis ${formatDay(until, today)})` : ""}
      </div>
      <div class="short">
        ${shown.map(
          ({ monday, words }) =>
            html`<button
              type="button"
              data-open-week=${monday}
              @click=${() => this._openWeek(monday)}
            >
              <span
                >${rangeLabel(monday, addDays(monday, 6), today)} ·
                ${words}</span
              >
              <span aria-hidden="true">›</span>
            </button>`,
        )}
        ${
          shown.length < weeks.length
            ? button(
                "all-weeks",
                "alle anzeigen",
                () => (this._allWeeks = true),
              )
            : nothing
        }
      </div>`;
  }
  private _renderTotals(week: WeekData) {
    const part = einsatzLine(week.totals);
    return html`<div class="totals">
        ${this._renderBooked(week)}
        ${part ? html`<div class="meta" data-einsatz-part>${part}</div>` : nothing}
      </div>
      ${this._renderTotal(week)}`;
  }
  private _status(show: boolean) {
    return html`<div class="status" role="status" data-notice>
      ${show ? this._message : ""}
    </div>`;
  }
  private _renderAxis(axis: Span) {
    const hours = [];
    for (let hour = 6; hour * 60 <= axis.to; hour += 6)
      if (hour * 60 >= axis.from) hours.push(hour);
    return html`<div class="axis" aria-hidden="true">
      <span class="scale">
        ${hours.map((hour) => {
          const left = percent(hour * 60, axis);
          const shift = left < 5 ? 0 : left > 95 ? 100 : 50;
          return html`<span
            style="left:${left.toFixed(2)}%;transform:translateX(-${shift}%)"
            >${hour > 24 ? hour - 24 : hour}</span
          >`;
        })}
      </span>
    </div>`;
  }
  private _creditNote(s: SessionView) {
    const { credited_h: credited, lasted_h: lasted } = s;
    if (!this._data!.crediting || s.kind !== "einsatz" || !s.confirmed)
      return "";
    if (s.no_credit) return "nicht angerechnet";
    if (credited === null) return "";
    if (s.estimated) return `geschätzt ${formatHours(credited)} h`;
    if (s.credit_date === null) return "";
    const short =
      lasted !== null && Math.round(credited * 60) < Math.round(lasted * 60);
    return short
      ? `angerechnet ${formatHours(credited)} von ${formatHours(lasted)}`
      : `angerechnet ${formatHours(credited)} h`;
  }
  private _renderSession(s: SessionView) {
    const open = this._openSession === s.id;
    const days = s.end_date ? daysBetween(s.date, s.end_date) : 0;
    const breaks = this._flag("show_breaks") ? s.breaks.length : 0;
    const unanswered = openBreak(s) ? " (offen)" : "";
    const meta = [
      `${KIND[s.kind]}${s.confirmed ? "" : " (unbestätigt)"}`,
      this._creditNote(s),
      breaks
        ? `${breaks} ${breaks === 1 ? "Pause" : "Pausen"}${unanswered}`
        : "",
      s.note,
    ];
    return html`<button
        type="button"
        class="row ${s.kind}"
        data-session=${s.id}
        aria-expanded=${open}
        @click=${() => this._toggleSession(s.id)}
      >
        <strong
          >${s.start_time}–${s.end_time ?? "läuft"}${days ? ` (+${days} Tag${days > 1 ? "e" : ""})` : ""}</strong
        >
        <span class="meta">${meta.filter(Boolean).join(" · ")}</span>
        <span class="end" aria-hidden="true">✎</span>
      </button>
      ${
        open
          ? html`<arbeitszeit-session-editor
              data-editor=${s.id}
              .hass=${this.hass}
              .session=${s}
              .showBreaks=${this._flag("show_breaks")}
              .crediting=${this._data!.crediting}
              .today=${this._data!.today}
              @az-changed=${this._changed}
              @az-done=${(e: CustomEvent<string>) => this._closeSession(e, s.id)}
            ></arbeitszeit-session-editor>`
          : nothing
      }`;
  }
  private _renderDetail(day: DayView, top: boolean) {
    return html`<div
      class="detail"
      data-detail=${day.date}
      @input=${this._typed}
      @change=${this._typed}
    >
      ${this._status(!top)}
      ${day.carried.map(
        (c) =>
          html`<p class="meta" data-carried>
            ${formatHours(c.hours)} h${c.estimated ? " (geschätzt)" : ""} vom
            Einsatz am ${weekdayName(c.date)}, ${c.start_time} Uhr
          </p>`,
      )}
      ${
        this._gone
          ? html`<p class="warn" role="alert" data-gone>
              Diese Sitzung wurde inzwischen gelöscht oder verschoben.
            </p>`
          : nothing
      }
      ${repeat(
        day.sessions,
        (s) => s.id,
        (s) => this._renderSession(s),
      )}
      <arbeitszeit-day-entry
        .hass=${this.hass}
        .day=${day}
        .today=${this._data!.today}
        @az-done=${this._changed}
      ></arbeitszeit-day-entry>
    </div>`;
  }
  protected view(week: WeekData) {
    const axis = axisFor(week.days.flatMap((d) => d.blocks));
    const breaks = this._flag("show_breaks");
    const top =
      this._where === "top" || !week.days.some((d) => d.date === this._openDay);
    return html`<div class="az">
      ${this._renderNav(week)} ${this._renderBooking(week)} ${this._status(top)}
      ${this._renderTotals(week)} ${this._renderAxis(axis)}
      ${repeat(
        week.days,
        (d) => d.date,
        (d) =>
          html`${dayRow(d, week, axis, this._openDay === d.date, breaks, () => this._toggleDay(d.date))}
          ${this._openDay === d.date ? this._renderDetail(d, top) : nothing}`,
      )}
      <div class="legend">
        <span><span class="key work" aria-hidden="true"></span> Arbeit</span>
        <span
          ><span class="key einsatz" aria-hidden="true"></span> Einsatz</span
        >
      </div>
    </div>`;
  }
  static styles = [cardStyles, viewStyles];
}
