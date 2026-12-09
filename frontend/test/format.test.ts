import { describe, expect, it } from "vitest";
import {
  formatDay,
  formatDelta,
  formatHours,
  weekLabel,
  weekdayShort,
} from "../src/logic/format";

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

describe("formatDelta", () => {
  it("shows the sign, with a real minus", () => {
    expect(formatDelta(0.2)).toBe("+0:12");
    expect(formatDelta(-0.6667)).toBe("−0:40");
  });
  it("has no sign for zero", () => {
    expect(formatDelta(0)).toBe("±0:00");
  });
});

describe("dates", () => {
  it("names the weekdays in German, Monday first", () => {
    expect([0, 1, 2, 3, 4, 5, 6].map(weekdayShort)).toEqual([
      "Mo",
      "Di",
      "Mi",
      "Do",
      "Fr",
      "Sa",
      "So",
    ]);
  });
  it("formats a day as DD.MM.", () => {
    expect(formatDay("2026-12-07")).toBe("07.12.");
  });
  it("labels a week with its ISO week number and range", () => {
    expect(weekLabel("2026-12-07", "2026-12-13")).toBe(
      "KW 50 · 07.12.–13.12.2026",
    );
  });
  it("uses the ISO week number across the new year", () => {
    expect(weekLabel("2026-12-28", "2027-01-03")).toContain("KW 53");
    expect(weekLabel("2027-01-04", "2027-01-10")).toContain("KW 1 ");
  });
});
