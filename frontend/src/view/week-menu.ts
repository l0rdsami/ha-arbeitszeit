import { defineElement } from "../boot";
import { html, nothing } from "lit";
import { FormElement, button, errorBox, textField } from "./form";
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
}
export class WeekMenu extends FormElement {
  static properties = {
    ...FormElement.properties,
    csv: { attribute: false },
    _fields: { state: true },
  };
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
  render() {
    const { period = "this_month" } = this._fields;
    return html`<div class="menu">
      ${errorBox(this._error)}
      <section>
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
    </div>`;
  }
}
defineElement("arbeitszeit-week-menu", WeekMenu);
