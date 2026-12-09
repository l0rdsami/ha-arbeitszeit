// STUB (tests-first commit): the cards are defined but render nothing.
import { LitElement } from "lit";

const TAGS = [
  "arbeitszeit-summary",
  "arbeitszeit-week",
  "arbeitszeit-sessions",
  "arbeitszeit-reviews",
  "arbeitszeit-detection",
];

for (const tag of TAGS) {
  if (customElements.get(tag)) continue;
  customElements.define(
    tag,
    class extends LitElement {
      setConfig(_config: Record<string, unknown>) {}
    },
  );
}
