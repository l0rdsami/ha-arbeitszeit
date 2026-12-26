import { describe, expect, it } from "vitest";

const defined = () =>
  ["arbeitszeit-panel", "arbeitszeit-summary", "arbeitszeit-week"].map(
    (tag) => customElements.get(tag) !== undefined,
  );

describe("loading before Home Assistant has set up its element registry", () => {
  it("defines nothing until Home Assistant defines its own elements", async () => {
    document.body.innerHTML = "<home-assistant></home-assistant>";
    await import("../src/main");
    expect(defined()).toEqual([false, false, false]);
    expect(
      (window as unknown as { customCards?: unknown[] }).customCards ?? [],
    ).toEqual([]);
    customElements.define("ha-card", class extends HTMLElement {});
    await new Promise((r) => setTimeout(r, 0));
    expect(defined()).toEqual([true, true, true]);
    expect(
      (
        window as unknown as { customCards: { type: string }[] }
      ).customCards.map((c) => c.type),
    ).toEqual([
      "arbeitszeit-summary",
      "arbeitszeit-week",
      "arbeitszeit-sessions",
      "arbeitszeit-detection",
    ]);
  });
});
