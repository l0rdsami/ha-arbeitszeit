import { css, html, nothing } from "lit";
import { repeat } from "lit/directives/repeat.js";
import { ArbeitszeitCard, cardStyles } from "../cards/base";
import { formatHours, hoursUnit, rangeLabel } from "../logic/format";
import { monthOf, openWeeks, tileOf, type Tile } from "../logic/overview";
import { addDays } from "../logic/week";
import type { OverviewData, OverviewWeek } from "../types";
import { button, errorBox } from "./form";
import { viewStyles } from "./styles";

const MONTHS = "Jan Feb Mär Apr Mai Jun Jul Aug Sep Okt Nov Dez".split(" ");

const longDate = (iso: string) =>
  new Date(`${iso}T00:00:00Z`).toLocaleDateString("de-DE", {
    day: "numeric",
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  });

const sum = (weeks: OverviewWeek[], of: (w: OverviewWeek) => number) =>
  weeks.reduce((total, w) => total + of(w), 0);

function grouped<T>(items: T[], key: (item: T) => string): [string, T[]][] {
  const groups = new Map<string, T[]>();
  for (const item of items)
    groups.set(key(item), [...(groups.get(key(item)) ?? []), item]);
  return [...groups];
}

export class ArbeitszeitOverview extends ArbeitszeitCard<OverviewData> {
  static properties = {
    ...ArbeitszeitCard.properties,
    _older: { state: true },
  };
  declare private _older: boolean;
  protected readonly defaultTitle = "Rückblick";
  protected readonly keepsData = true;
  constructor() {
    super();
    this._older = false;
    this._config = { type: "overview" };
  }
  protected message() {
    return { type: "arbeitszeit/overview" };
  }
  protected accepts(data: OverviewData) {
    this._emit("az-overview", data);
    return true;
  }
  protected body(): never {
    throw new Error("the overview renders itself");
  }
  private _emit(name: string, detail: unknown) {
    this.dispatchEvent(new CustomEvent(name, { detail }));
  }
  focusWeek(monday: string) {
    this.renderRoot
      .querySelector<HTMLElement>(`[data-week="${monday}"]`)
      ?.focus({ preventScroll: true });
  }
  private _tile(week: OverviewWeek, today: string) {
    const { word, spoken, style }: Tile = tileOf(week, today);
    const end = addDays(week.week_start, 6);
    const days = [week.week_start, end].map((d) => Number(d.slice(8)));
    return html`<button
      type="button"
      class="tile ${style}"
      data-week=${week.week_start}
      aria-label="${rangeLabel(week.week_start, end, today)}: ${spoken}"
      @click=${() => this._emit("az-open", week)}
    >
      <span>${days[0]}.–${days[1]}.</span>
      <strong class=${word.length > 8 ? "long" : ""}>${word}</strong>
    </button>`;
  }
  private _head(data: OverviewData) {
    const open = openWeeks(data);
    const missing = sum(open, (w) => Math.max(w.open_h, 0));
    const calls = sum(open, (w) => w.calls);
    return html`<div class="head">
      <div>
        <h2>
          ${
            open.length
              ? `${open.length} ${open.length === 1 ? "Woche" : "Wochen"} offen`
              : "Alles eingetragen"
          }
        </h2>
        <p class="meta">
          ${missing ? html`<span>${hoursUnit(missing)} fehlen</span>` : nothing}
          ${
            calls
              ? html`<span
                  >${calls}
                  ${calls === 1 ? "Gutschrift fehlt" : "Gutschriften fehlen"}</span
                >`
              : nothing
          }
        </p>
      </div>
      ${
        open.length
          ? button(
              "show-open",
              "Ansehen",
              () => this._emit("az-open", open[0]),
              "primary",
            )
          : nothing
      }
    </div>`;
  }
  private _months(data: OverviewData) {
    const months = grouped(data.weeks, monthOf).reverse();
    const years = grouped(data.weeks, (w) => monthOf(w).slice(0, 4));
    const totals = new Map(years);
    const newest = months[0]?.[0] ?? "";
    const oldest = `${Number(newest.slice(0, 4)) - 1}${newest.slice(4)}`;
    const shown = this._older ? months : months.filter(([m]) => m > oldest);
    return html`${repeat(
      grouped(shown, ([month]) => month.slice(0, 4)),
      ([year]) => year,
      ([year, inYear]) => {
        const weeks = totals.get(year)!;
        return html`<div class="year" data-year=${year}>
            <span>${year}</span>
            <span
              >zu Hause
              <strong
                >${formatHours(sum(weeks, (w) => w.worked_h))}</strong
              ></span
            >
            <span
              >eingetragen
              <strong
                >${formatHours(sum(weeks, (w) => w.booked_h ?? 0))}</strong
              ></span
            >
          </div>
          ${repeat(
            inYear,
            ([month]) => month,
            ([month, list]) =>
              html`<div class="month" data-month=${month}>
                <span class="name"
                  >${MONTHS[Number(month.slice(5)) - 1]}<span class="meta hours"
                    >${Math.round(sum(list, (w) => w.worked_h))} h</span
                  ></span
                >
                <div class="tiles">
                  ${repeat(
                    list,
                    (w) => w.week_start,
                    (w) => this._tile(w, data.today),
                  )}
                </div>
              </div>`,
          )}`;
      },
    )}
    ${
      shown.length < months.length
        ? button("older", "Ältere anzeigen", () => (this._older = true))
        : nothing
    }`;
  }
  render() {
    const data = this._data;
    return html`<div class="az">
      ${errorBox(this._error)}
      ${
        data
          ? html`${this._head(data)} ${this._months(data)}
              <p class="meta">
                Aufgezeichnet seit ${longDate(data.start_date)}
              </p>`
          : this._error
            ? nothing
            : html`<p class="meta">Lädt …</p>`
      }
    </div>`;
  }
  static styles = [
    cardStyles,
    viewStyles,
    css`
      .head {
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 8px;
        padding-bottom: 8px;
        border-bottom: 1px solid var(--divider-color);
      }
      h2 {
        font-size: 20px;
        font-weight: 500;
        margin: 0;
      }
      p {
        margin: 2px 0 0;
      }
      .head p span {
        margin-right: 12px;
        white-space: nowrap;
      }
      .year {
        display: flex;
        flex-wrap: wrap;
        gap: 4px 16px;
        padding: 4px 0;
      }
      .month {
        display: flex;
        gap: 4px;
        margin-bottom: 4px;
      }
      .name {
        flex: 0 0 40px;
        display: flex;
        flex-direction: column;
        justify-content: center;
      }
      .tiles {
        container-type: inline-size;
        flex: 1;
        display: grid;
        grid-template-columns: repeat(5, minmax(0, 1fr));
        gap: 4px;
      }
      .az .tile {
        display: flex;
        flex-direction: column;
        justify-content: center;
        align-items: center;
        min-width: 0;
        min-height: 44px;
        padding: 0;
        line-height: 1.2;
        font-size: 13px;
        border: 2px solid transparent;
        background: var(--az-neutral);
      }
      .tile strong {
        font-weight: 400;
        white-space: nowrap;
      }
      .tile .long {
        font-size: 11px;
      }
      @container (max-width: 250px) {
        .az .tile {
          font-size: 11px;
        }
        .tile .long {
          font-size: 9px;
        }
      }
      .az .tile.open,
      .az .tile.missing {
        border-color: var(--az-einsatz);
      }
      .tile.open strong,
      .tile.missing strong {
        font-weight: 700;
      }
      .az .tile.missing {
        background: var(--az-einsatz);
        color: #111;
      }
      .az .tile.now {
        border: 1px dashed var(--secondary-text-color);
        background: none;
      }
      .az .tile.off {
        background: none;
        color: var(--secondary-text-color);
      }
      [data-action="older"] {
        width: 100%;
      }
    `,
  ];
}
