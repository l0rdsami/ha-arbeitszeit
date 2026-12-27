import { describe, expect, it } from "vitest";
import { formatDay, formatHours } from "../src/logic/format";
describe("formatHours", () => {
  it.each([
    [7.25, "7:15"],
    [0, "0:00"],
    [3.4667, "3:28"],
    [7.99999, "8:00"],
    [12.5, "12:30"],
  ])("%s h is %s", (hours, text) => {
    expect(formatHours(hours)).toBe(text);
  });
});
describe("dates", () => {
  it("formats a day as DD.MM.", () => {
    expect(formatDay("2026-12-07")).toBe("07.12.");
  });
});
