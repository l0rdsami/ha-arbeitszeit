import { css, html, nothing } from "lit";
import { validTime } from "../logic/edit";
import { formatDay, localParts } from "../logic/format";
import type { OpenReview, PendingBreak, WeekData } from "../types";
import { ArbeitszeitCard, cardStyles } from "./base";

interface Correcting {
  id: string;
  startDate: string;
  endDate: string;
  start: string;
  end: string;
}

export class ArbeitszeitReviewsCard extends ArbeitszeitCard<WeekData> {
  static properties = {
    ...ArbeitszeitCard.properties,
    _correcting: { state: true },
    _correctError: { state: true },
  };

  declare private _correcting?: Correcting;
  declare private _correctError?: string;

  protected readonly defaultTitle = "Offene Fragen";
  protected message() {
    return { type: "arbeitszeit/week" };
  }

  private _hidden() {
    const empty =
      !!this._data &&
      !this._error &&
      !this._data.open_reviews.length &&
      !this._data.pending_breaks.length;
    return empty && this._flag("hide_when_empty", false);
  }

  render() {
    return this._hidden() ? nothing : super.render();
  }

  updated() {
    this.toggleAttribute("hidden", this._hidden());
  }

  // The same call the notification actions and the panel make, so the
  // integration clears its notifications on this path too.
  private _review(review: OpenReview, decision: "confirm" | "reject") {
    return this._act(() =>
      this._service("review_shadow", { session_id: review.id, decision }),
    );
  }

  protected busy() {
    return !!this._correcting;
  }

  private _startCorrection(r: OpenReview) {
    const tz = this.hass?.config?.time_zone;
    const start = localParts(r.start, tz);
    const end = r.end ? localParts(r.end, tz) : undefined;
    this._correcting = {
      id: r.id,
      startDate: start.date,
      endDate: end?.date ?? start.date,
      start: start.time,
      end: end?.time ?? "",
    };
    this._correctError = undefined;
  }

  private _setCorrection(field: "start" | "end", value: string) {
    if (this._correcting)
      this._correcting = { ...this._correcting, [field]: value };
  }

  private async _saveCorrection() {
    const c = this._correcting;
    if (!c) return;
    if (!validTime(c.start) || !validTime(c.end)) {
      this._correctError = "Bitte die Uhrzeit als HH:MM eingeben.";
      return;
    }
    const pad = (t: string) => (t.length === 4 ? `0${t}` : t);
    this._correctError = undefined;
    try {
      await this._service("review_shadow", {
        session_id: c.id,
        decision: "correct",
        start: `${c.startDate} ${pad(c.start)}:00`,
        end: `${c.endDate} ${pad(c.end)}:00`,
      });
    } catch (err) {
      this._correctError = this._errorText(err);
      return;
    }
    this._correcting = undefined;
    await this._load();
  }

  private _renderCorrection(c: Correcting) {
    const input = (name: "start" | "end", label: string, value: string) =>
      html`<label
        >${label}
        <input
          type="time"
          data-field=${name}
          .value=${value}
          @input=${(e: Event) =>
            this._setCorrection(name, (e.target as HTMLInputElement).value)}
      /></label>`;
    return html`<div class="fields">
        ${input("start", "Beginn", c.start)} ${input("end", "Ende", c.end)}
      </div>
      ${this._renderError(this._correctError)}
      <span class="buttons">
        <button
          class="primary"
          data-action="save-correction"
          @click=${() => this._saveCorrection()}
        >
          Speichern
        </button>
        <button
          data-action="cancel-correction"
          @click=${() => (this._correcting = undefined)}
        >
          Abbrechen
        </button>
      </span>`;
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

  protected body(week: WeekData) {
    if (!week.open_reviews.length && !week.pending_breaks.length)
      return html`<p class="meta">Keine offenen Fragen.</p>`;
    return html`
      ${week.open_reviews.map(
        (r) =>
          html`<div class="question" data-review=${r.id}>
            <span>${r.text}</span>
            ${
              this._correcting?.id === r.id
                ? this._renderCorrection(this._correcting)
                : html`<span class="buttons">
                    <button
                      class="primary"
                      data-action="confirm"
                      @click=${() => this._review(r, "confirm")}
                    >
                      Stimmt
                    </button>
                    <button
                      data-action="reject"
                      @click=${() => this._review(r, "reject")}
                    >
                      Stimmt nicht
                    </button>
                    <button
                      data-action="correct"
                      @click=${() => this._startCorrection(r)}
                    >
                      Korrigieren
                    </button>
                  </span>`
            }
          </div>`,
      )}
      ${week.pending_breaks.map(
        (b) =>
          html`<div class="question" data-break=${b.id}>
            <span
              >Pause ${formatDay(b.date)} ${b.start_time}–${b.end_time}
              abziehen?</span
            >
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
    `;
  }

  static styles = [
    cardStyles,
    css`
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
      .question {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 8px;
        padding: 6px 0;
      }
    `,
  ];
}
