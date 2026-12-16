import { css, html, nothing } from "lit";
import { cardStyles } from "./cards/base";
import {
  ArbeitszeitWeekCard,
  button,
  field,
  weekStyles,
} from "./cards/week-card";
import {
  formatDay,
  formatDelta,
  formatHours,
  weekdayIndex,
  weekdayShort,
} from "./logic/format";
import type { DayView, WeekData } from "./types";
const FORM_LABELS: Record<string, string> = {
  sitzung_nachtragen: "Sitzung nachtragen",
  sitzung_korrigieren: "Sitzung korrigieren",
  abwesenheit_eintragen: "Urlaub / Krank",
  gebuchte_stunden: "Gebuchte Stunden",
  saldo_korrektur: "Saldo-Korrektur",
  einsatz_bearbeiten: "Einsatz bearbeiten",
};
const ABSENCE: Record<string, string> = {
  urlaub: "Urlaub",
  krank: "Krank",
  gleittag: "Gleittag",
  sonstiges: "Sonstiges",
  buerotag: "Bürotag",
};
const EXPORT_PERIODS: Record<string, string> = {
  this_week: "Diese Woche",
  last_week: "Letzte Woche",
  this_month: "Dieser Monat",
  last_month: "Letzter Monat",
  this_year: "Dieses Jahr",
  last_year: "Letztes Jahr",
  custom: "Eigener Zeitraum",
};
export class ArbeitszeitPanel extends ArbeitszeitWeekCard {
  static properties = {
    ...ArbeitszeitWeekCard.properties,
    narrow: { type: Boolean, reflect: true },
    _exportPeriod: { state: true },
    _exportFrom: { state: true },
    _exportTo: { state: true },
  };
  declare narrow: boolean;
  declare private _exportPeriod: string;
  declare private _exportFrom: string;
  declare private _exportTo: string;
  protected readonly defaultTitle = "Arbeitszeit";
  constructor() {
    super();
    this.narrow = false;
    this._exportPeriod = "this_month";
    this._exportFrom = "";
    this._exportTo = "";
    this._config = { type: "panel" };
  }
  protected body(): never {
    throw new Error("the panel renders itself");
  }
  private _openForm(entityId: string) {
    this.dispatchEvent(
      new CustomEvent("hass-more-info", {
        detail: { entityId },
        bubbles: true,
        composed: true,
      }),
    );
  }
  private async _export() {
    this._actionError = undefined;
    const custom = this._exportPeriod === "custom";
    try {
      const file = await this.hass!.callWS<{ url: string; name: string }>({
        type: "arbeitszeit/export",
        period: this._exportPeriod,
        ...(custom && this._exportFrom && { from: this._exportFrom }),
        ...(custom && this._exportTo && { to: this._exportTo }),
      });
      const link = document.createElement("a");
      link.href = file.url;
      link.download = file.name;
      link.click();
    } catch (err) {
      this._actionError = this._errorText(err);
    }
  }
  private _renderExport() {
    return html`<section class="forms">
      <h2>CSV herunterladen</h2>
      <div class="buttons">
        <select
          data-field="export-period"
          @change=${(e: Event) =>
            (this._exportPeriod = (e.target as HTMLSelectElement).value)}
        >
          ${Object.entries(EXPORT_PERIODS).map(
            ([value, label]) =>
              html`<option
                value=${value}
                ?selected=${value === this._exportPeriod}
              >
                ${label}
              </option>`,
          )}
        </select>
        ${
          this._exportPeriod === "custom"
            ? html`${field(
                "export-from",
                "Von",
                this._exportFrom,
                (v) => (this._exportFrom = v),
                "date",
              )}${field(
                "export-to",
                "Bis",
                this._exportTo,
                (v) => (this._exportTo = v),
                "date",
              )}`
            : nothing
        }
        ${button("export", "Herunterladen", () => this._export())}
      </div>
    </section>`;
  }
  private _renderDay(day: DayView, today: string) {
    const index = weekdayIndex(day.date);
    const credited = day.worked_h + day.einsatz_credit_h;
    const share =
      day.target_h > 0
        ? Math.min(credited / day.target_h, 1)
        : credited > 0
          ? 1
          : 0;
    return html`<section
      class="day ${day.date === today ? "today" : ""}"
      data-day=${day.date}
    >
      <header>
        <strong>${weekdayShort(index)} ${formatDay(day.date)}</strong>
        ${
          day.absence
            ? html`<span class="badge"
                >${ABSENCE[day.absence] ?? day.absence}</span
              >`
            : nothing
        }
        <span class="figures">
          Ist ${formatHours(credited)} · Soll ${formatHours(day.target_h)}
          ${
            day.target_h > 0 || credited > 0
              ? html`· ${formatDelta(credited - day.target_h)}`
              : nothing
          }
        </span>
      </header>
      <div class="bar">
        <div style="width:${Math.round(share * 100)}%"></div>
      </div>
      ${
        day.einsatz_credit_h > 0
          ? html`<div class="meta">
              Einsatz angerechnet ${formatHours(day.einsatz_credit_h)}
            </div>`
          : nothing
      }
      ${
        day.booked_h !== null
          ? html`<div class="meta">
              Gebucht ${formatHours(day.booked_h)}
              ${day.diff_h !== null ? html`(${formatDelta(day.diff_h)})` : nothing}
            </div>`
          : nothing
      }
      ${
        day.sessions.length
          ? html`<ul>
              ${day.sessions.map((s) => this._session(s, true))}
            </ul>`
          : nothing
      }
    </section>`;
  }
  private _renderQuestions(week: WeekData) {
    if (!week.pending_breaks.length) return nothing;
    return html`<section class="questions">
      <h2>Offene Fragen</h2>
      ${this._breakQuestions(week)}
    </section>`;
  }
  private _renderForms(week: WeekData) {
    const forms = Object.keys(FORM_LABELS).filter((name) => week.forms[name]);
    return html`<section class="forms">
      <h2>Formulare</h2>
      ${
        forms.length
          ? html`<div class="buttons">
              ${forms.map(
                (name) =>
                  html`<button
                    data-form=${name}
                    @click=${() => this._openForm(week.forms[name])}
                  >
                    ${FORM_LABELS[name]}
                  </button>`,
              )}
            </div>`
          : html`<p class="meta">
              Noch keine Formular-Skripte angelegt (Blueprints „Arbeitszeit:
              …“).
            </p>`
      }
    </section>`;
  }
  render() {
    const week = this._data;
    return html`
      <div class="topbar">
        <ha-menu-button
          .hass=${this.hass}
          .narrow=${this.narrow}
        ></ha-menu-button>
        <h1>Arbeitszeit</h1>
      </div>
      <main>
        ${this._renderError(this._error)}
        ${this._renderError(this._actionError)}
        ${
          week
            ? html`
                ${this._weekNav(week)}
                <div class="totals">
                  <div>
                    <small>Ist</small
                    >${formatHours(week.totals.worked_h + week.totals.credit_h)}
                  </div>
                  <div>
                    <small>Soll</small>${formatHours(week.totals.target_h)}
                  </div>
                  <div>
                    <small>Differenz</small>${formatDelta(week.totals.delta_h)}
                  </div>
                </div>
                ${this._renderQuestions(week)}
                ${week.days.map((d) => this._renderDay(d, week.today))}
                ${this._renderForms(week)} ${this._renderExport()}
              `
            : this._error
              ? nothing
              : html`<p class="meta">Lädt …</p>`
        }
      </main>
    `;
  }
  static styles = [
    cardStyles,
    weekStyles,
    css`
      :host {
        min-height: 100%;
        background: var(--primary-background-color);
        font-family: var(--paper-font-body1_-_font-family, Roboto, sans-serif);
      }
      .topbar {
        display: flex;
        align-items: center;
        gap: 8px;
        height: 56px;
        padding: 0 12px;
        background: var(--app-header-background-color, var(--primary-color));
        color: var(--app-header-text-color, #fff);
      }
      h1 {
        font-size: 20px;
        font-weight: 400;
        margin: 0;
      }
      h2 {
        font-size: 16px;
        margin: 0 0 8px;
      }
      main {
        max-width: 900px;
        margin: 0 auto;
        padding: 16px;
        box-sizing: border-box;
      }
      :host([narrow]) main {
        padding: 8px;
      }
      .weeknav {
        margin-bottom: 12px;
      }
      .totals {
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 8px;
        margin-bottom: 12px;
        text-align: center;
        font-size: 20px;
      }
      .totals small {
        display: block;
        font-size: 12px;
        color: var(--secondary-text-color);
      }
      .day,
      .questions,
      .forms {
        background: var(--card-background-color, #fff);
        border-radius: var(--ha-card-border-radius, 12px);
        box-shadow: var(--ha-card-box-shadow, 0 1px 3px rgba(0, 0, 0, 0.2));
        padding: 12px;
        margin-bottom: 12px;
      }
      .day.today {
        outline: 2px solid var(--primary-color);
      }
      .day header {
        display: flex;
        flex-wrap: wrap;
        align-items: baseline;
        gap: 8px;
      }
      .figures {
        margin-left: auto;
        color: var(--secondary-text-color);
      }
      .badge {
        background: var(--secondary-background-color);
        border-radius: 8px;
        padding: 0 8px;
        font-size: 12px;
      }
      .bar {
        height: 6px;
        border-radius: 3px;
        background: var(--divider-color);
        margin: 8px 0;
      }
      .bar div {
        height: 100%;
        border-radius: 3px;
        background: var(--primary-color);
      }
      ul {
        margin: 8px 0 0;
      }
      .fields .note {
        flex: 1;
        min-width: 160px;
      }
      input {
        min-height: 20px;
      }
      .question {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 8px;
        padding: 6px 0;
      }
      :host([narrow]) .buttons {
        width: 100%;
        margin-left: 0;
      }
      :host([narrow]) .buttons button {
        flex: 1;
      }
      :host([narrow]) .figures {
        margin-left: 0;
        width: 100%;
      }
    `,
  ];
}
