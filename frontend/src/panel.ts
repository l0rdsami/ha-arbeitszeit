import { css, html, nothing } from "lit";
import { ArbeitszeitWeekCard, button } from "./cards/week-card";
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
  erkennung_korrigieren: "Erkennung korrigieren",
};
const ABSENCE: Record<string, string> = {
  urlaub: "Urlaub",
  krank: "Krank",
  gleittag: "Gleittag",
  sonstiges: "Sonstiges",
  buerotag: "Bürotag",
};
export class ArbeitszeitPanel extends ArbeitszeitWeekCard {
  static properties = {
    ...ArbeitszeitWeekCard.properties,
    narrow: { type: Boolean, reflect: true },
  };
  declare narrow: boolean;
  protected readonly defaultTitle = "Arbeitszeit";
  protected correctionLabel = "Korrektur speichern";
  constructor() {
    super();
    this.narrow = false;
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
    if (!week.open_reviews.length && !week.pending_breaks.length)
      return nothing;
    const script = week.forms.erkennung_korrigieren;
    return html`<section class="questions">
      <h2>Offene Fragen</h2>
      ${this._questions(week, () =>
        script
          ? button("correct-form", "Formular", () => this._openForm(script))
          : nothing,
      )}
    </section>`;
  }
  private _renderForms(week: WeekData) {
    const forms = Object.keys(FORM_LABELS).filter(
      (name) => week.forms[name] && name !== "erkennung_korrigieren",
    );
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
                ${this._renderForms(week)}
              `
            : this._error
              ? nothing
              : html`<p class="meta">Lädt …</p>`
        }
      </main>
    `;
  }
  static styles = css`
    :host {
      display: block;
      min-height: 100%;
      background: var(--primary-background-color);
      color: var(--primary-text-color);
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
      display: flex;
      align-items: center;
      gap: 8px;
      margin-bottom: 12px;
    }
    .weeknav .label {
      flex: 1;
      text-align: center;
      font-weight: 500;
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
    .meta {
      color: var(--secondary-text-color);
      font-size: 13px;
    }
    ul {
      list-style: none;
      margin: 8px 0 0;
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
    .buttons {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-left: auto;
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
    .fields .note {
      flex: 1;
      min-width: 160px;
    }
    input {
      font: inherit;
      padding: 8px;
      min-height: 20px;
      border: 1px solid var(--divider-color);
      border-radius: 8px;
      background: var(--card-background-color, #fff);
      color: var(--primary-text-color);
    }
    button {
      font: inherit;
      min-height: 40px;
      padding: 0 14px;
      border-radius: 20px;
      border: 1px solid var(--divider-color);
      background: var(--card-background-color, #fff);
      color: var(--primary-text-color);
      cursor: pointer;
    }
    button.primary {
      background: var(--primary-color);
      border-color: var(--primary-color);
      color: var(--text-primary-color, #fff);
    }
    button.danger {
      background: var(--error-color, #db4437);
      border-color: var(--error-color, #db4437);
      color: #fff;
    }
    .error {
      background: var(--error-color, #db4437);
      color: #fff;
      border-radius: 8px;
      padding: 8px 12px;
      margin: 8px 0;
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
  `;
}
