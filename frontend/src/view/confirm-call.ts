import { defineElement } from "../boot";
import { html, nothing } from "lit";
import { FormElement, button, errorBox } from "./form";

export class ConfirmCall extends FormElement {
  static properties = {
    ...FormElement.properties,
    session: { attribute: false },
    label: {},
    cls: {},
  };
  declare session: string;
  declare label: string;
  declare cls?: string;
  protected backTo = "[data-action=confirm-einsatz]";
  private _confirm() {
    const query = { session_id: this.session, confirm: true };
    return this.guard(null, query, async () => {
      const message = {
        type: "arbeitszeit/confirm_session",
        session_id: this.session,
      };
      const done = await this.send(() => this.hass!.callWS(message));
      this.emit("az-changed", done ? "Bestätigt" : "");
    });
  }
  render() {
    return html`${this._question ? nothing : button("confirm-einsatz", this.label, () => this._confirm(), this.cls)}
    ${errorBox(this._error)} ${this.renderQuestion()}`;
  }
}
defineElement("arbeitszeit-confirm-call", ConfirmCall);
