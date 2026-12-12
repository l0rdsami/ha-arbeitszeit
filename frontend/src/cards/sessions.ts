import { css, html, nothing } from "lit";
import type { Edit } from "../logic/edit";
import {
  formatDay,
  weekLabel,
  weekdayIndex,
  weekdayShort,
} from "../logic/format";
import { isCurrentWeek } from "../logic/week";
import type { SessionView, WeekData } from "../types";
import { cardStyles } from "./base";
import { ArbeitszeitWeekCard } from "./week-card";

const KIND = { work: "Arbeit", einsatz: "Einsatz" } as const;

export class ArbeitszeitSessionsCard extends ArbeitszeitWeekCard {
  protected readonly defaultTitle = "Sitzungen";

  private _input(name: keyof Edit, label: string, value: string, type: string) {
    return html`<label
      >${label}
      <input
        type=${type}
        data-field=${name}
        .value=${value}
        @input=${(e: Event) =>
          this._setField(name, (e.target as HTMLInputElement).value)}
    /></label>`;
  }

  private _renderSession(s: SessionView) {
    const editing = this._editing?.id === s.id ? this._editing : undefined;
    if (editing) {
      return html`<li class="session editing" data-session=${s.id}>
        <div class="fields">
          ${this._input("start", "Beginn", editing.start, "time")}
          ${this._input("end", "Ende", editing.end, "time")}
          ${this._input("note", "Notiz", editing.note, "text")}
        </div>
        ${this._renderError(this._editError)}
        <div class="buttons">
          <button
            class="primary"
            data-action="save"
            @click=${() => this._save(s)}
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
    const asking = this._confirmDelete === s.id;
    return html`<li class="session" data-session=${s.id}>
      <span class="times">${s.start_time}–${s.end_time ?? "läuft"}</span>
      <span class="kind ${s.kind}">${KIND[s.kind]}</span>
      ${s.note ? html`<span class="meta">${s.note}</span>` : nothing}
      ${
        this._flag("show_breaks")
          ? s.breaks.map(
              (b) =>
                html`<span class="meta"
                  >Pause
                  ${b.start_time}–${b.end_time}${
                    b.status === "deducted" ? " (abgezogen)" : ""
                  }</span
                >`,
            )
          : nothing
      }
      <span class="buttons">
        ${
          asking
            ? html`<button
                  class="danger"
                  data-action="confirm-delete"
                  @click=${() => this._delete(s)}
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
                  @click=${() => this._startEdit(s)}
                >
                  Bearbeiten
                </button>
                <button
                  data-action="delete"
                  @click=${() => {
                    this._confirmDelete = s.id;
                    this._editing = undefined;
                  }}
                >
                  Löschen
                </button>`
        }
      </span>
    </li>`;
  }

  protected body(week: WeekData) {
    const days = week.days.filter((d) => d.sessions.length);
    return html`
      <nav class="weeknav">
        <button
          data-action="prev-week"
          aria-label="Vorige Woche"
          @click=${() => this._go(-1)}
        >
          ‹
        </button>
        <span class="label">${weekLabel(week.week_start, week.week_end)}</span>
        <button
          data-action="next-week"
          aria-label="Nächste Woche"
          @click=${() => this._go(1)}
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
      ${
        days.length
          ? days.map(
              (d) =>
                html`<section data-day=${d.date}>
                  <strong
                    >${weekdayShort(weekdayIndex(d.date))}
                    ${formatDay(d.date)}</strong
                  >
                  <ul>
                    ${d.sessions.map((s) => this._renderSession(s))}
                  </ul>
                </section>`,
            )
          : html`<p class="meta">Keine Sitzungen in dieser Woche.</p>`
      }
    `;
  }

  static styles = [
    cardStyles,
    css`
      .weeknav {
        display: flex;
        align-items: center;
        gap: 8px;
        margin-bottom: 8px;
      }
      .weeknav .label {
        flex: 1;
        text-align: center;
        font-weight: 500;
      }
      ul {
        list-style: none;
        margin: 4px 0 8px;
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
    `,
  ];
}
