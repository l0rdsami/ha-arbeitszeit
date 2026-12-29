import { expect, it } from "vitest";
import { defineElement } from "../src/boot";
import "../src/main";

it.each([
  "arbeitszeit-panel",
  "arbeitszeit-overview",
  "arbeitszeit-status-bar",
  "arbeitszeit-day-entry",
  "arbeitszeit-week-booking",
  "arbeitszeit-week-menu",
  "arbeitszeit-session-editor",
  "arbeitszeit-open-calls",
  "arbeitszeit-confirm-call",
])("defines %s as soon as the bundle is loaded", (tag) => {
  expect(customElements.get(tag)).toBeDefined();
});

it("keeps the element of a bundle that is already loaded", () => {
  const first = customElements.get("arbeitszeit-panel");
  defineElement("arbeitszeit-panel", class extends HTMLElement {});
  expect(customElements.get("arbeitszeit-panel")).toBe(first);
});

it("leaves every definition to defineElement", () => {
  const sources = import.meta.glob("../src/**/*.ts", {
    query: "?raw",
    import: "default",
    eager: true,
  });
  const direct = Object.entries(sources)
    .filter(([, code]) => String(code).includes("customElements.define("))
    .map(([file]) => file);
  expect(direct).toEqual(["../src/boot.ts"]);
});
