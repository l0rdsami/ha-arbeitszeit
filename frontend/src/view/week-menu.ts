import { html, nothing } from "lit";
import { FormElement, button, errorBox, hoursField, textField } from "./form";
const EXPORT_PERIODS: Record<string, string> = {
  this_week: "Diese Woche",
  last_week: "Letzte Woche",
  this_month: "Dieser Monat",
  last_month: "Letzter Monat",
  this_year: "Dieses Jahr",
  last_year: "Letztes Jahr",
  custom: "Eigener Zeitraum",
};
interface Fields {
  period?: string;
  from?: string;
  to?: string;
  amount?: string;
  reason?: string;
  date?: string;
}
export class WeekMenu extends FormElement {
  static properties = {
    ...FormElement.properties,
    today: { attribute: false },
    csv: { attribute: false },
    _fields: { state: true },
  };
  declare today: string;
  declare csv?: string;
  declare private _fields: Fields;
  constructor() {
    super();
    this._fields = {};
  }
  willUpdate(changed: Map<string, unknown>) {
    const [year, month] = (this.csv ?? "").split("-").map(Number);
    if (!changed.has("csv") || !month) return;
    const last = new Date(Date.UTC(year, month, 0)).getUTCDate();
    const pad = (n: number) => String(n).padStart(2, "0");
    const from = `${year}-${pad(month)}-01`;
    this._set({
      period: "custom",
      from,
      to: `${year}-${pad(month)}-${pad(last)}`,
    });
  }
  get dirty() {
    const { amount, reason, date } = this._fields;
    return [amount, reason, date].some((value) => value !== undefined);
  }
  private _set(change: Fields) {
    this._fields = { ...this._fields, ...change };
  }
  private _export() {
    const { period = "this_month", from, to } = this._fields;
    const custom = period === "custom";
    return this.send(async () => {
      const file = await this.hass!.callWS<{ url: string; name: string }>({
        type: "arbeitszeit/export",
        period,
        ...(custom && from && { from }),
        ...(custom && to && { to }),
      });
      const link = document.createElement("a");
      link.href = file.url;
      link.download = file.name;
      link.click();
    });
  }
  private async _adjust() {
    const { amount = "", reason = "", date = this.today } = this._fields;
    if (!amount.trim() || !reason.trim())
      return (this._error = "Bitte Stunden und Grund eingeben.");
    if (!date) return (this._error = "Bitte ein Datum eingeben.");
    const hours = amount.trim().replace("−", "-");
    const data = { hours, reason, date };
    if (await this.send(() => this.service("adjust_balance", data)))
      this.emit("az-done", "Saldo korrigiert");
  }
  render() {
    const { period = "this_month" } = this._fields;
    return html`<div class="menu">
      ${errorBox(this._error)}
      <section
        @input=${(e: Event) => e.stopPropagation()}
        @change=${(e: Event) => e.stopPropagation()}
      >
        <h3>CSV herunterladen</h3>
        <div class="fields">
          <label class="field"
            >Zeitraum
            <select
              data-field="export-period"
              @change=${(e: Event) =>
                this._set({ period: (e.target as HTMLSelectElement).value })}
            >
              ${Object.entries(EXPORT_PERIODS).map(
                ([value, label]) =>
                  html`<option value=${value} ?selected=${value === period}>
                    ${label}
                  </option>`,
              )}
            </select></label
          >
          ${
            period === "custom"
              ? html`${textField("export-from", "Von", this._fields.from ?? "", (from) => this._set({ from }), { type: "date" })}
                ${textField("export-to", "Bis", this._fields.to ?? "", (to) => this._set({ to }), { type: "date" })}`
              : nothing
          }
        </div>
        <div class="actions">
          ${button("export", "Herunterladen", () => this._export())}
        </div>
      </section>
      <form
        @submit=${(e: Event) => {
          e.preventDefault();
          void this._adjust();
        }}
      >
        <h3>Saldo-Korrektur</h3>
        <div class="fields">
          ${hoursField("amount", "Stunden (z. B. −1:30)", this._fields.amount ?? "", (amount) => this._set({ amount }), { negative: true })}
          ${textField("reason", "Grund", this._fields.reason ?? "", (reason) => this._set({ reason }), { cls: "grow" })}
          ${textField("date", "Datum", this._fields.date ?? this.today, (date) => this._set({ date }), { type: "date" })}
        </div>
        <div class="actions">
          <button type="submit" data-action="adjust">Korrigieren</button>
        </div>
      </form>
    </div>`;
  }
}
if (!customElements.get("arbeitszeit-week-menu"))
  customElements.define("arbeitszeit-week-menu", WeekMenu);
