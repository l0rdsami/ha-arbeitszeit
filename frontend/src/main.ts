import { ArbeitszeitPanel } from "./panel";

if (!customElements.get("arbeitszeit-panel")) {
  customElements.define("arbeitszeit-panel", ArbeitszeitPanel);
}
import "./cards";
