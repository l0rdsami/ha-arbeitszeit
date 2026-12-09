import { describe, expect, it } from "vitest";
import { isCurrentWeek, shiftWeek } from "../src/logic/week";

describe("shiftWeek", () => {
  it("moves by whole weeks", () => {
    expect(shiftWeek("2026-12-07", 1)).toBe("2026-12-14");
    expect(shiftWeek("2026-12-07", -1)).toBe("2026-11-30");
    expect(shiftWeek("2026-12-07", 0)).toBe("2026-12-07");
  });
  it("crosses the year", () => {
    expect(shiftWeek("2026-12-28", 1)).toBe("2027-01-04");
    expect(shiftWeek("2027-01-04", -2)).toBe("2026-12-21");
  });
  it("is not thrown off by the clock change", () => {
    expect(shiftWeek("2027-03-22", 1)).toBe("2027-03-29");
    expect(shiftWeek("2027-10-25", 1)).toBe("2027-11-01");
  });
});

describe("isCurrentWeek", () => {
  it("is true when today lies within the week", () => {
    expect(isCurrentWeek("2026-12-07", "2026-12-13")).toBe(true);
    expect(isCurrentWeek("2026-12-07", "2026-12-07")).toBe(true);
    expect(isCurrentWeek("2026-12-07", "2026-12-14")).toBe(false);
    expect(isCurrentWeek("2026-12-07", "2026-12-06")).toBe(false);
  });
});
