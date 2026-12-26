import { defineCards } from "./cards";
import { ArbeitszeitPanel } from "./panel";
function define() {
  if (!customElements.get("arbeitszeit-panel")) {
    customElements.define("arbeitszeit-panel", ArbeitszeitPanel);
  }
  defineCards();
}
const booting =
  document.querySelector("home-assistant") !== null &&
  customElements.get("ha-card") === undefined;
if (booting) void customElements.whenDefined("ha-card").then(define);
else define();
