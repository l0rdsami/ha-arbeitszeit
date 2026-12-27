import { describe, expect, it } from "vitest";

const sources = import.meta.glob("../src/**/*.ts", {
  query: "?raw",
  import: "default",
  eager: true,
});
const all = Object.values(sources).join("\n");
const tags = [
  ...all.matchAll(/defineElement\(\s*"([a-z-]+)"/g),
  ...all.matchAll(/tag: "([a-z-]+)"/g),
].flatMap((m) => [m[1], ...(m[0].startsWith("tag") ? [`${m[1]}-editor`] : [])]);
const defined = () =>
  tags.filter((tag) => customElements.get(tag) !== undefined);

describe("loading before Home Assistant has set up its element registry", () => {
  it("finds every element of the bundle", () => {
    expect(tags).toEqual(
      expect.arrayContaining([
        "arbeitszeit-panel",
        "arbeitszeit-status-bar",
        "arbeitszeit-day-entry",
        "arbeitszeit-week-booking",
        "arbeitszeit-week-menu",
        "arbeitszeit-overview",
        "arbeitszeit-session-editor",
        "arbeitszeit-summary",
        "arbeitszeit-detection-editor",
      ]),
    );
    expect(tags.length).toBe(17);
  });
  it("registers elements only through boot.ts or the card list", () => {
    for (const [file, code] of Object.entries(sources)) {
      if (file.endsWith("/boot.ts") || file.endsWith("/cards/index.ts"))
        continue;
      expect(code, file).not.toContain("customElements.define(");
    }
  });
  it("defines nothing until Home Assistant defines its own elements", async () => {
    document.body.innerHTML = "<home-assistant></home-assistant>";
    await import("../src/main");
    expect(defined()).toEqual([]);
    expect(
      (window as unknown as { customCards?: unknown[] }).customCards ?? [],
    ).toEqual([]);
    customElements.define("ha-card", class extends HTMLElement {});
    await new Promise((r) => setTimeout(r, 0));
    expect(defined().sort()).toEqual([...tags].sort());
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
