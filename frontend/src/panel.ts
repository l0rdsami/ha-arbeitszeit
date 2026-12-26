import { css, html, nothing } from "lit";
import {
  formatDay,
  hoursUnit,
  weekdayShort,
  weekdayIndex,
} from "./logic/format";
import { daysBetween } from "./logic/week";
import type {
  EinsatzQuestion,
  OpenQuestion,
  PendingBreak,
  Planned,
  WeekData,
} from "./types";
import { button, errorBox, hoursField } from "./view/form";
import { ABSENCE } from "./view/labels";
import "./view/status-bar";
import { barStyles } from "./view/status-bar";
import { ArbeitszeitView } from "./view/week-view";
export class ArbeitszeitPanel extends ArbeitszeitView {
  static properties = {
    ...ArbeitszeitView.properties,
    narrow: { type: Boolean, reflect: true },
    _deleting: { state: true },
    _credit: { state: true },
    _allCalls: { state: true },
  };
  declare narrow: boolean;
  declare private _deleting?: string;
  declare private _credit: Record<string, string>;
  declare private _allCalls: boolean;
  protected readonly defaultTitle = "Arbeitszeit";
  constructor() {
    super();
    this.narrow = false;
    this._credit = {};
    this._allCalls = false;
    this._config = { type: "panel" };
  }
  protected body(): never {
    throw new Error("the panel renders itself");
  }
  private async _answer(brk: PendingBreak, deduct: boolean) {
    await this._act(() =>
      this.hass!.callWS({
        type: "arbeitszeit/answer_break",
        break_id: brk.id,
        deduct,
      }),
    );
    await this.updateComplete;
    const root = this.renderRoot;
    if (root.querySelector(`[data-break="${brk.id}"]`)) return;
    (
      root.querySelector<HTMLElement>(".questions button") ??
      root.querySelector<HTMLElement>("[data-status]")
    )?.focus();
  }
  private async _reply(question: OpenQuestion, answer: string) {
    await this._act(() =>
      this.hass!.callWS({
        type: "arbeitszeit/answer_question",
        answer,
        session_id: question.session_id,
        asked: question.asked,
      }),
    );
    await this.updateComplete;
    this.renderRoot.querySelector<HTMLElement>("[data-status]")?.focus();
  }
  private _renderQuestion(q: OpenQuestion) {
    const away = q.kind === "away";
    return html`<div class="line" data-question=${q.kind}>
      <span
        >${away ? `Weg seit ${q.since}. Arbeitszeit beenden?` : `Arbeitszeit läuft seit ${q.since}. Noch dabei?`}</span
      >
      <span class="actions end">
        ${
          away
            ? html`${button("stop-left", `Als ich gegangen bin (${q.since})`, () => this._reply(q, "stop_left"), "primary")}
              ${button("stop-now", "Jetzt", () => this._reply(q, "stop_now"))}
              ${button("continue", "Weiterarbeiten", () => this._reply(q, "continue"))}`
            : html`${button("continue", "Weiterarbeiten", () => this._reply(q, "continue"), "primary")}
              ${button("stop-now", "Jetzt beenden", () => this._reply(q, "stop_now"))}`
        }
      </span>
    </div>`;
  }
  private async _decide(q: EinsatzQuestion, call: () => Promise<unknown>) {
    await this._act(call);
    await this.updateComplete;
    const root = this.renderRoot;
    if (root.querySelector(`[data-einsatz-question="${q.session_id}"]`)) return;
    const next =
      root.querySelector<HTMLElement>("[data-einsatz-question] button") ??
      root.querySelector<HTMLElement>(`[data-day="${q.date}"]`) ??
      root.querySelector<HTMLElement>("[data-action=menu]");
    next?.focus();
  }
  private _creditCall(q: EinsatzQuestion, data: Record<string, unknown>) {
    return this._decide(q, async () => {
      await this.hass!.callService("arbeitszeit", "edit_einsatz", {
        session_id: q.session_id,
        ...data,
      });
      delete this._credit[q.session_id];
    });
  }
  private _confirmCall(q: EinsatzQuestion) {
    return this._decide(q, () =>
      this.hass!.callWS({
        type: "arbeitszeit/confirm_session",
        session_id: q.session_id,
      }),
    );
  }
  private async _askDelete(id: string, asking: boolean) {
    this._deleting = asking ? id : undefined;
    await this.updateComplete;
    const wanted = asking ? "cancel-delete" : "delete-einsatz";
    this.renderRoot
      .querySelector<HTMLElement>(
        `[data-einsatz-question="${id}"] [data-action=${wanted}]`,
      )
      ?.focus();
  }
  private async _deleteCall(q: EinsatzQuestion) {
    this._deleting = undefined;
    await this._decide(q, () =>
      this.hass!.callService("arbeitszeit", "delete_session", {
        session_id: q.session_id,
      }),
    );
  }
  private _renderOpenCall(q: EinsatzQuestion, today: string) {
    const id = q.session_id;
    const span = `${weekdayShort(weekdayIndex(q.date))} ${formatDay(q.date, today)} ${q.start_time}–${q.end_time}`;
    const save = (e: Event) => {
      e.preventDefault();
      const hours = this._credit[id]?.trim();
      if (hours) void this._creditCall(q, { employer_credit_hours: hours });
    };
    return html`<div class="line" data-einsatz-question=${id}>
      <span
        >Einsatz ${span} · Gutschrift offen
        <span class="meta">geschätzt ${hoursUnit(q.estimate_h!)}</span></span
      >
      <form class="actions end" @submit=${save}>
        ${hoursField(
          `credit-${id}`,
          "Stunden laut Arbeitgeber",
          this._credit[id] ?? "",
          (value) => (this._credit = { ...this._credit, [id]: value }),
          { placeholder: "0:45", aria: `Gutschrift für ${span}` },
        )}
        <button
          type="submit"
          data-action="save-credit"
          ?disabled=${!this._credit[id]?.trim()}
        >
          Speichern
        </button>
        ${button("credit-none", "Nicht angerechnet", () => this._creditCall(q, { no_credit: true }))}
      </form>
    </div>`;
  }
  private _renderEinsatzQuestion(q: EinsatzQuestion, week: WeekData) {
    const old = daysBetween(q.date, week.today) > 6;
    const date = old ? ` ${formatDay(q.date, week.today)}` : "";
    const span = `${weekdayShort(weekdayIndex(q.date))}${date} ${q.start_time}–${q.end_time}`;
    if (q.kind === "open") return this._renderOpenCall(q, week.today);
    return html`<div class="line" data-einsatz-question=${q.session_id}>
      <span>Einsatz ${span} ist unbestätigt und zählt noch nicht.</span>
      <span class="actions end">
        ${button("confirm-einsatz", "Bestätigen", () => this._confirmCall(q), "primary")}
        ${
          this._deleting === q.session_id
            ? html`${button("confirm-delete", "Wirklich löschen", () => this._deleteCall(q), "danger")}
              ${button("cancel-delete", "Nein", () => this._askDelete(q.session_id, false))}`
            : button(
                "delete-einsatz",
                "Löschen",
                () => this._askDelete(q.session_id, true),
                "danger-text",
              )
        }
      </span>
    </div>`;
  }
  private _renderQuestions(week: WeekData) {
    const calls = week.einsatz_questions.filter((q) => q.kind !== "credit_day");
    if (!week.pending_breaks.length && !week.question && !calls.length)
      return nothing;
    const started = (q: EinsatzQuestion) => `${q.date} ${q.start_time}`;
    const open = calls
      .filter((q) => q.kind === "open")
      .sort((a, b) => started(a).localeCompare(started(b)));
    const shown = this._allCalls ? open : open.slice(0, 3);
    return html`<section class="box questions az">
      <h2>Offene Fragen</h2>
      ${week.question ? this._renderQuestion(week.question) : nothing}
      ${[...calls.filter((q) => q.kind !== "open"), ...shown].map((q) =>
        this._renderEinsatzQuestion(q, week),
      )}
      ${
        shown.length < open.length
          ? html`<div class="line">
              ${button("all-calls", `alle ${open.length} Einsätze anzeigen`, () => (this._allCalls = true))}
            </div>`
          : nothing
      }
      ${week.pending_breaks.map(
        (b) =>
          html`<div class="line" data-break=${b.id}>
            <span
              >Pause ${formatDay(b.date)} ${b.start_time}–${b.end_time}
              abziehen?</span
            >
            <span class="actions end">
              ${button("deduct", "Ja, abziehen", () => this._answer(b, true), "primary")}
              ${button("keep", "Nein, war Arbeit", () => this._answer(b, false))}
            </span>
          </div>`,
      )}
    </section>`;
  }
  private _renderPlanned({ planned, today }: WeekData) {
    if (!planned?.length) return nothing;
    const line = ({ kind, first, last, days }: Planned) => {
      const until = last === first ? "" : `–${formatDay(last, today)}`;
      return html`<button
        type="button"
        data-planned=${first}
        @click=${() => this._openDate(first)}
      >
        ${ABSENCE[kind] ?? kind} ${formatDay(first, today)}${until} · ${days}
        ${days === 1 ? "Tag" : "Tage"}
      </button>`;
    };
    return html`<section class="box planned az" data-section="planned">
      <h2>Geplant</h2>
      ${planned.map(line)}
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
        ${errorBox(this._actionError || this._error)}
        ${
          week
            ? html`<section class="box current">
                  <arbeitszeit-status-bar
                    .hass=${this.hass}
                    .current=${week}
                    .reload=${this._reload}
                    .lock=${this._barLock}
                  ></arbeitszeit-status-bar>
                </section>
                ${this._renderQuestions(week)}
                <section class="box">${this.view(week)}</section>
                ${this._renderPlanned(week)}`
            : this._error
              ? nothing
              : html`<p class="meta">Lädt …</p>`
        }
      </main>
    `;
  }
  static styles = [
    ...ArbeitszeitView.styles,
    barStyles,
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
        max-width: 760px;
        margin: 0 auto;
        padding: 16px;
        box-sizing: border-box;
      }
      :host([narrow]) main {
        padding: 8px;
      }
      .box {
        background: var(--card-background-color, #fff);
        border-radius: var(--ha-card-border-radius, 12px);
        box-shadow: var(--ha-card-box-shadow, 0 1px 3px rgba(0, 0, 0, 0.2));
        padding: 8px 0 0;
        margin-bottom: 12px;
        overflow: hidden;
      }
      .current,
      .questions,
      .planned {
        padding: 12px;
      }
      .az.planned button {
        display: block;
        width: 100%;
        text-align: left;
        border: 0;
        padding: 0 4px;
        background: none;
      }
    `,
  ];
}
