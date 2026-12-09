import { LitElement, css, html, nothing } from "lit";
import {
  buildEditSession,
  errorMessage,
  padTime,
  validTime,
  type Edit,
} from "./logic/edit";
import {
  formatDay,
  formatDelta,
  formatHours,
  weekLabel,
  weekdayIndex,
  weekdayShort,
} from "./logic/format";
import { isCurrentWeek, shiftWeek } from "./logic/week";
import type {
  DayView,
  Hass,
  OpenReview,
  PendingBreak,
  SessionView,
  WeekData,
} from "./types";

const FORM_LABELS: Record<string, string> = {
  sitzung_nachtragen: "Sitzung nachtragen",
  sitzung_korrigieren: "Sitzung korrigieren",
  abwesenheit_eintragen: "Urlaub / Krank",
  gebuchte_stunden: "Gebuchte Stunden",
  saldo_korrektur: "Saldo-Korrektur",
  einsatz_bearbeiten: "Einsatz bearbeiten",
  erkennung_korrigieren: "Erkennung korrigieren",
};
const REFRESH_MS = 60_000;
const KIND = { work: "Arbeit", einsatz: "Einsatz" } as const;
const ABSENCE: Record<string, string> = {
  urlaub: "Urlaub",
  krank: "Krank",
  gleittag: "Gleittag",
  sonstiges: "Sonstiges",
  buerotag: "Bürotag",
};

interface Editing extends Edit {
  id: string;
}

export class ArbeitszeitPanel extends LitElement {
  static properties = {
    hass: { attribute: false },
    narrow: { type: Boolean, reflect: true },
    _week: { state: true },
    _loadError: { state: true },
    _editing: { state: true },
    _editError: { state: true },
    _confirmDelete: { state: true },
    _actionError: { state: true },
    _correcting: { state: true },
    _correctError: { state: true },
  };

  // `declare`: reactive properties must not be class fields (Lit's accessors)
  declare hass?: Hass;
  declare narrow: boolean;
  declare private _week?: WeekData;
  declare private _loadError?: string;
  declare private _editing?: Editing;
  declare private _editError?: string;
  declare private _confirmDelete?: string;
  declare private _actionError?: string;
  declare private _correcting?: Editing;
  declare private _correctError?: string;
  private _weekStart?: string;
  private _loaded = false;
  private _timer?: ReturnType<typeof setInterval>;
  private _unsubscribe?: () => void;
  private _subscribing = false;

  constructor() {
    super();
    this.narrow = false;
  }

  connectedCallback() {
    super.connectedCallback();
    this._timer = setInterval(() => {
      if (!this._editing) void this._load();
    }, REFRESH_MS);
    if (this._loaded) void this._subscribe();
  }

  disconnectedCallback() {
    super.disconnectedCallback();
    clearInterval(this._timer);
    this._unsubscribe?.();
    this._unsubscribe = undefined;
  }

  /** Reload as soon as the integration reports a change (e.g. an answer on the phone). */
  private async _subscribe() {
    if (!this.hass || this._unsubscribe || this._subscribing) return;
    this._subscribing = true;
    try {
      const stop = await this.hass.connection.subscribeMessage(
        () => void this._load(),
        { type: "arbeitszeit/subscribe" },
      );
      if (this.isConnected) this._unsubscribe = stop;
      else stop();
    } catch {
      // the timer still refreshes
    } finally {
      this._subscribing = false;
    }
  }

  private _message(err: unknown): string {
    return errorMessage(err, (key, values) => this.hass!.localize(key, values));
  }

  willUpdate(changed: Map<string, unknown>) {
    if (changed.has("hass") && this.hass && !this._loaded) {
      this._loaded = true;
      void this._start();
    }
  }

  private async _start() {
    try {
      // the integration's German error texts
      await this.hass!.loadBackendTranslation("exceptions", "arbeitszeit");
    } catch {
      // errors then show HA's own text
    }
    void this._subscribe();
    await this._load();
  }

  private async _load() {
    if (!this.hass) return;
    try {
      const message: Record<string, unknown> = { type: "arbeitszeit/week" };
      if (this._weekStart) message.week_start = this._weekStart;
      this._week = await this.hass.callWS<WeekData>(message);
      this._loadError = undefined;
    } catch (err) {
      this._loadError = this._message(err);
    }
  }

  private async _go(weeks: number | "today") {
    if (!this._week) return;
    this._weekStart =
      weeks === "today" ? undefined : shiftWeek(this._week.week_start, weeks);
    this._editing = undefined;
    this._confirmDelete = undefined;
    await this._load();
  }

  /** Run a call; an error stays on screen, success reloads the week. */
  private async _act(call: () => Promise<unknown>): Promise<boolean> {
    this._actionError = undefined;
    try {
      await call();
    } catch (err) {
      this._actionError = this._message(err);
      return false;
    }
    await this._load();
    return true;
  }

  private _service(service: string, data: Record<string, unknown>) {
    return this.hass!.callService("arbeitszeit", service, data);
  }

  private _startEdit(session: SessionView) {
    this._editing = {
      id: session.id,
      start: session.start_time,
      end: session.end_time ?? "",
      note: session.note,
    };
    this._editError = undefined;
    this._confirmDelete = undefined;
  }

  private _setField(field: keyof Edit, value: string) {
    if (this._editing) this._editing = { ...this._editing, [field]: value };
  }

  private _setCorrection(field: "start" | "end", value: string) {
    if (this._correcting)
      this._correcting = { ...this._correcting, [field]: value };
  }

  private async _save(session: SessionView) {
    const edit = this._editing;
    if (!edit) return;
    if (!validTime(edit.start) || (edit.end !== "" && !validTime(edit.end))) {
      this._editError = "Bitte die Uhrzeit als HH:MM eingeben.";
      return;
    }
    if (edit.end === "" && !session.running) {
      this._editError = "Bitte ein Ende eingeben.";
      return;
    }
    const data = buildEditSession(session, edit);
    if (!data) {
      this._editError = "Nichts geändert.";
      return;
    }
    this._editError = undefined;
    try {
      await this._service("edit_session", data);
    } catch (err) {
      this._editError = this._message(err);
      return;
    }
    this._editing = undefined;
    await this._load();
  }

  private async _delete(session: SessionView) {
    this._confirmDelete = undefined;
    await this._act(() =>
      this._service("delete_session", { session_id: session.id }),
    );
  }

  private _review(review: OpenReview, decision: "confirm" | "reject") {
    return this._act(() =>
      this._service("review_shadow", { session_id: review.id, decision }),
    );
  }

  private _startCorrection(review: OpenReview) {
    this._correcting = {
      id: review.id,
      start: review.start_time,
      end: review.end_time,
      note: "",
    };
    this._correctError = undefined;
    this._editing = undefined;
  }

  private async _saveCorrection(review: OpenReview) {
    const fix = this._correcting;
    if (!fix) return;
    if (!validTime(fix.start) || !validTime(fix.end)) {
      this._correctError = "Bitte die Uhrzeit als HH:MM eingeben.";
      return;
    }
    this._correctError = undefined;
    try {
      await this._service("review_shadow", {
        session_id: review.id,
        decision: "correct",
        start: `${review.date} ${padTime(fix.start)}:00`,
        end: `${review.end_date} ${padTime(fix.end)}:00`,
      });
    } catch (err) {
      this._correctError = this._message(err);
      return;
    }
    this._correcting = undefined;
    await this._load();
  }

  private _answerBreak(brk: PendingBreak, deduct: boolean) {
    return this._act(() =>
      this.hass!.callWS({
        type: "arbeitszeit/answer_break",
        break_id: brk.id,
        deduct,
      }),
    );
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

  private _renderError(message?: string) {
    return message
      ? html`<div class="error" data-error role="alert">${message}</div>`
      : nothing;
  }

  private _renderSession(session: SessionView) {
    const editing =
      this._editing?.id === session.id ? this._editing : undefined;
    if (editing) {
      return html`<li class="session editing" data-session=${session.id}>
        <div class="fields">
          <label
            >Beginn
            <input
              type="time"
              data-field="start"
              .value=${editing.start}
              @input=${(e: Event) =>
                this._setField("start", (e.target as HTMLInputElement).value)}
          /></label>
          <label
            >Ende
            <input
              type="time"
              data-field="end"
              .value=${editing.end}
              @input=${(e: Event) =>
                this._setField("end", (e.target as HTMLInputElement).value)}
          /></label>
          <label class="note"
            >Notiz
            <input
              type="text"
              data-field="note"
              .value=${editing.note}
              @input=${(e: Event) =>
                this._setField("note", (e.target as HTMLInputElement).value)}
          /></label>
        </div>
        ${this._renderError(this._editError)}
        <div class="buttons">
          <button
            data-action="save"
            class="primary"
            @click=${() => this._save(session)}
          >
            Speichern
          </button>
          <button
            data-action="cancel"
            @click=${() => {
              this._editing = undefined;
              this._editError = undefined;
            }}
          >
            Abbrechen
          </button>
        </div>
      </li>`;
    }
    const asking = this._confirmDelete === session.id;
    return html`<li class="session" data-session=${session.id}>
      <span class="times">
        ${session.start_time}–${session.end_time ?? "läuft"}
      </span>
      <span class="kind ${session.kind}">${KIND[session.kind]}</span>
      ${session.note ? html`<span class="note-text">${session.note}</span>` : nothing}
      ${session.breaks.map(
        (b) =>
          html`<span class="break"
            >Pause ${b.start_time}–${b.end_time}
            ${b.status === "deducted" ? "(abgezogen)" : ""}</span
          >`,
      )}
      <span class="buttons">
        ${
          asking
            ? html`<button
                  data-action="confirm-delete"
                  class="danger"
                  @click=${() => this._delete(session)}
                >
                  Wirklich löschen
                </button>
                <button
                  data-action="cancel-delete"
                  @click=${() => (this._confirmDelete = undefined)}
                >
                  Nein
                </button>`
            : html`<button
                  data-action="edit"
                  @click=${() => this._startEdit(session)}
                >
                  Bearbeiten
                </button>
                <button
                  data-action="delete"
                  @click=${() => {
                    this._confirmDelete = session.id;
                    this._editing = undefined;
                  }}
                >
                  Löschen
                </button>`
        }
      </span>
    </li>`;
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
              ${day.sessions.map((s) => this._renderSession(s))}
            </ul>`
          : nothing
      }
    </section>`;
  }

  private _renderReview(review: OpenReview, week: WeekData) {
    const fix =
      this._correcting?.id === review.id ? this._correcting : undefined;
    const script = week.forms.erkennung_korrigieren;
    return html`<div class="question" data-review=${review.id}>
      <span>${review.text}</span>
      ${
        fix
          ? html`<div class="fields">
                <label
                  >Beginn
                  <input
                    type="time"
                    data-field="start"
                    .value=${fix.start}
                    @input=${(e: Event) =>
                      this._setCorrection(
                        "start",
                        (e.target as HTMLInputElement).value,
                      )}
                /></label>
                <label
                  >Ende
                  <input
                    type="time"
                    data-field="end"
                    .value=${fix.end}
                    @input=${(e: Event) =>
                      this._setCorrection(
                        "end",
                        (e.target as HTMLInputElement).value,
                      )}
                /></label>
              </div>
              ${this._renderError(this._correctError)}
              <span class="buttons">
                <button
                  class="primary"
                  data-action="save-correction"
                  @click=${() => this._saveCorrection(review)}
                >
                  Korrektur speichern
                </button>
                <button
                  data-action="cancel-correction"
                  @click=${() => {
                    this._correcting = undefined;
                    this._correctError = undefined;
                  }}
                >
                  Abbrechen
                </button>
              </span>`
          : html`<span class="buttons">
              <button
                class="primary"
                data-action="confirm"
                @click=${() => this._review(review, "confirm")}
              >
                Stimmt
              </button>
              <button
                data-action="reject"
                @click=${() => this._review(review, "reject")}
              >
                Stimmt nicht
              </button>
              <button
                data-action="correct"
                @click=${() => this._startCorrection(review)}
              >
                Korrigieren
              </button>
              ${
                script
                  ? html`<button
                      data-action="correct-form"
                      @click=${() => this._openForm(script)}
                    >
                      Formular
                    </button>`
                  : nothing
              }
            </span>`
      }
    </div>`;
  }

  private _renderQuestions(week: WeekData) {
    if (!week.open_reviews.length && !week.pending_breaks.length)
      return nothing;
    return html`<section class="questions">
      <h2>Offene Fragen</h2>
      ${week.open_reviews.map((r) => this._renderReview(r, week))}
      ${week.pending_breaks.map(
        (b) =>
          html`<div class="question" data-break=${b.id}>
            <span>
              Pause ${formatDay(b.date)} ${b.start_time}–${b.end_time} abziehen?
            </span>
            <span class="buttons">
              <button
                class="primary"
                data-action="deduct"
                @click=${() => this._answerBreak(b, true)}
              >
                Ja, abziehen
              </button>
              <button
                data-action="keep"
                @click=${() => this._answerBreak(b, false)}
              >
                Nein, war Arbeit
              </button>
            </span>
          </div>`,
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
    const week = this._week;
    return html`
      <div class="topbar">
        <ha-menu-button
          .hass=${this.hass}
          .narrow=${this.narrow}
        ></ha-menu-button>
        <h1>Arbeitszeit</h1>
      </div>
      <main>
        ${this._renderError(this._loadError)}
        ${this._renderError(this._actionError)}
        ${
          week
            ? html`
                <nav class="weeknav">
                  <button
                    data-action="prev-week"
                    @click=${() => this._go(-1)}
                    aria-label="Vorige Woche"
                  >
                    ‹
                  </button>
                  <span class="label"
                    >${weekLabel(week.week_start, week.week_end)}</span
                  >
                  <button
                    data-action="next-week"
                    @click=${() => this._go(1)}
                    aria-label="Nächste Woche"
                  >
                    ›
                  </button>
                  ${
                    isCurrentWeek(week.week_start, week.today)
                      ? nothing
                      : html`<button
                          data-action="this-week"
                          @click=${() => this._go("today")}
                        >
                          Heute
                        </button>`
                  }
                </nav>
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
            : this._loadError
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
    .break,
    .note-text {
      color: var(--secondary-text-color);
      font-size: 13px;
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
