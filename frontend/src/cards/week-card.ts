import { buildEditSession, validTime, type Edit } from "../logic/edit";
import { shiftWeek } from "../logic/week";
import type { OpenReview, PendingBreak, SessionView, WeekData } from "../types";
import { ArbeitszeitCard } from "./base";

export interface Editing extends Edit {
  id: string;
}

/** What the sessions card, the reviews card and the panel share: the week
 * command, week navigation, inline session editing and the review answers. */
export abstract class ArbeitszeitWeekCard extends ArbeitszeitCard<WeekData> {
  static properties = {
    ...ArbeitszeitCard.properties,
    _editing: { state: true },
    _editError: { state: true },
    _confirmDelete: { state: true },
  };

  declare protected _editing?: Editing;
  declare protected _editError?: string;
  declare protected _confirmDelete?: string;
  protected _weekStart?: string;

  protected message() {
    return {
      type: "arbeitszeit/week",
      ...(this._weekStart && { week_start: this._weekStart }),
    };
  }

  protected busy() {
    return !!this._editing;
  }

  protected async _go(weeks: number | "today") {
    if (!this._data) return;
    this._weekStart =
      weeks === "today" ? undefined : shiftWeek(this._data.week_start, weeks);
    this._editing = undefined;
    this._confirmDelete = undefined;
    await this._load();
  }

  protected _startEdit(s: SessionView) {
    this._editing = {
      id: s.id,
      start: s.start_time,
      end: s.end_time ?? "",
      note: s.note,
    };
    this._editError = undefined;
    this._confirmDelete = undefined;
  }

  protected _setField(field: keyof Edit, value: string) {
    if (this._editing) this._editing = { ...this._editing, [field]: value };
  }

  protected async _save(session: SessionView) {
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
      this._editError = this._errorText(err);
      return;
    }
    this._editing = undefined;
    await this._load();
  }

  protected async _delete(session: SessionView) {
    this._confirmDelete = undefined;
    await this._act(() =>
      this._service("delete_session", { session_id: session.id }),
    );
  }

  protected _review(review: OpenReview, decision: "confirm" | "reject") {
    return this._act(() =>
      this._service("review_shadow", { session_id: review.id, decision }),
    );
  }

  protected _answerBreak(brk: PendingBreak, deduct: boolean) {
    return this._act(() =>
      this.hass!.callWS({
        type: "arbeitszeit/answer_break",
        break_id: brk.id,
        deduct,
      }),
    );
  }
}
