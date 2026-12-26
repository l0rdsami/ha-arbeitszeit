import { html } from "lit";
import { formatDay, formatDelta } from "../logic/format";
import type { StoredCorrection } from "../types";
import { FormElement, button, errorBox } from "./form";
export class BalanceList extends FormElement {
  static properties = {
    ...FormElement.properties,
    start: { attribute: false },
    corrections: { attribute: false },
    today: { attribute: false },
    _deleting: { state: true },
  };
  declare start: { date: string; hours: number };
  declare corrections: StoredCorrection[];
  declare today: string;
  declare private _deleting?: string;
  private async _ask(id: string) {
    this._deleting = id;
    await this.focusOn(`[data-correction="${id}"] [data-action=cancel-delete]`);
  }
  private async _cancel(id: string) {
    this._deleting = undefined;
    await this.focusOn(
      `[data-correction="${id}"] [data-action=delete-correction]`,
    );
  }
  private async _delete(id: string) {
    this._deleting = undefined;
    const sent = await this.send(() =>
      this.service("delete_adjustment", { id }),
    );
    if (sent) this.emit("az-changed", "Saldo-Korrektur gelöscht");
  }
  private _note(c: StoredCorrection) {
    if (c.date < this.start.date) return " (zählt nicht: vor dem Start)";
    return c.date > this.today ? " (zählt ab diesem Tag)" : "";
  }
  private _row(c: StoredCorrection) {
    const reason = c.reason ? ` · ${c.reason}` : "";
    return html`<div class="line" data-correction=${c.id}>
      <span
        >${formatDay(c.date, this.today)} ${formatDelta(c.hours)}
        h${reason}${this._note(c)}</span
      >
      <span class="end">
        ${
          this._deleting === c.id
            ? html`${button("confirm-delete", "Wirklich löschen", () => this._delete(c.id), "danger")}
              ${button("cancel-delete", "Nein", () => this._cancel(c.id))}`
            : button(
                "delete-correction",
                "Löschen",
                () => this._ask(c.id),
                "danger-text",
              )
        }
      </span>
    </div>`;
  }
  render() {
    return html`<div class="menu">
      <p>
        Startsaldo ${formatDelta(this.start.hours)} h am
        ${formatDay(this.start.date, this.today)}
      </p>
      ${
        this.corrections.length
          ? this.corrections.map((c) => this._row(c))
          : html`<p class="meta">Keine Korrekturen.</p>`
      }
      ${errorBox(this._error)}
    </div>`;
  }
}
if (!customElements.get("arbeitszeit-balance"))
  customElements.define("arbeitszeit-balance", BalanceList);
