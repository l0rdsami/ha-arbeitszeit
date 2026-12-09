import { css, html, nothing } from "lit";
import { formatDay } from "../logic/format";
import type { OpenReview, PendingBreak, WeekData } from "../types";
import { ArbeitszeitCard, cardStyles } from "./base";

export class ArbeitszeitReviewsCard extends ArbeitszeitCard<WeekData> {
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

  protected body(week: WeekData) {
    if (!week.open_reviews.length && !week.pending_breaks.length)
      return html`<p class="meta">Keine offenen Fragen.</p>`;
    const form = week.forms.erkennung_korrigieren;
    return html`
      ${week.open_reviews.map(
        (r) =>
          html`<div class="question" data-review=${r.id}>
            <span>${r.text}</span>
            <span class="buttons">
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
              ${
                form
                  ? html`<button
                      data-action="correct"
                      @click=${() => this._openForm(form)}
                    >
                      Korrigieren
                    </button>`
                  : nothing
              }
            </span>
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
