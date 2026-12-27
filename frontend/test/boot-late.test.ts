import { describe, expect, it } from "vitest";

describe("loading after Home Assistant is up", () => {
  it("defines everything at once", async () => {
    document.body.innerHTML = "<home-assistant></home-assistant>";
    customElements.define("ha-card", class extends HTMLElement {});
    await import("../src/main");
    for (const tag of ["arbeitszeit-panel"])
      expect(customElements.get(tag), tag).toBeDefined();
  });
});
