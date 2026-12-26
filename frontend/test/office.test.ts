import { beforeEach, describe, expect, it } from "vitest";
import "../src/main";
import type { Hass, WeekData } from "../src/types";
import {
  WEEK,
  day,
  fakeHass,
  input,
  press,
  q,
  settle,
  t,
  text,
  type,
  type FakeHass,
} from "./fixtures";
type Panel = HTMLElement & { hass: Hass; updateComplete: Promise<boolean> };
const weekWith = (days: Record<number, Record<string, unknown>>): WeekData => ({
  ...WEEK,
  days: [0, 1, 2, 3, 4, 5, 6].map((i) => day(i, days[i])),
  pending_breaks: [],
});
async function mount(week: WeekData) {
  const hass = fakeHass({ "arbeitszeit/week": week });
  const el = document.createElement("arbeitszeit-panel") as Panel;
  el.hass = hass;
  document.body.appendChild(el);
  await settle(el);
  return { el, hass };
}
const calls = (hass: FakeHass) =>
  hass.callService.mock.calls.map((c) => [c[1], c[2]]);
const notes = (el: HTMLElement, date: string) =>
  t(q(el, `[data-day="${date}"] .notes`));
const figures = (el: HTMLElement, date: string) =>
  t(q(el, `[data-day="${date}"] .figures`));
beforeEach(() => {
  document.body.innerHTML = "";
});
const WITHOUT = { 2: { absence: "buerotag", target_h: 0, worked_h: 1 } };
const WITH = {
  2: {
    absence: "buerotag",
    target_h: 7,
    worked_h: 7,
    office_h: 6,
    recorded_h: 1,
  },
};
describe("a Bürotag without office hours", () => {
  it("says that it does not count and why", async () => {
    const { el } = await mount(weekWith(WITHOUT));
    expect(notes(el, "2026-12-09")).toContain(
      "Bürotag, zählt nicht: Bürozeit fehlt",
    );
  });
  it("shows no difference in the row", async () => {
    const { el } = await mount(
      weekWith({ 0: { absence: "buerotag", target_h: 0, worked_h: 1 } }),
    );
    expect(figures(el, "2026-12-07")).toBe("1:00 ");
  });
  it("offers a button that opens the hours field", async () => {
    const { el } = await mount(weekWith(WITHOUT));
    expect(text(el)).toContain("Bürotag, zählt nicht: Bürozeit fehlt");
    await press(el, "[data-action=office]");
    expect(input(el, "office")).not.toBeNull();
  });
  it("saves the entered hours by the service", async () => {
    const { el, hass } = await mount(weekWith(WITHOUT));
    await press(el, "[data-action=office]");
    type(el, "office", "6,5");
    await press(el, "[data-action=save]");
    expect(calls(hass)).toEqual([
      ["set_office_hours", { date: "2026-12-09", hours: "6,5" }],
    ]);
  });
  it("sends an explicit 0 as entered", async () => {
    const { el, hass } = await mount(weekWith(WITHOUT));
    await press(el, "[data-action=office]");
    type(el, "office", "0");
    await press(el, "[data-action=save]");
    expect(calls(hass)).toEqual([
      ["set_office_hours", { date: "2026-12-09", hours: "0" }],
    ]);
  });
  it("shows the reading of the typed hours", async () => {
    const { el } = await mount(weekWith(WITHOUT));
    await press(el, "[data-action=office]");
    type(el, "office", "7,5");
    await settle(el);
    expect(t(q(el, "[data-preview]"))).toBe("= 7:30 h");
  });
  it("shows the refusal of the backend and keeps the field", async () => {
    const { el, hass } = await mount(weekWith(WITHOUT));
    hass.callService.mockRejectedValueOnce({
      code: "service_validation_error",
      message: "Validation error: Abgelehnt",
    });
    await press(el, "[data-action=office]");
    type(el, "office", "viel");
    await press(el, "[data-action=save]");
    expect(t(q(el, "[data-error]"))).toBe("Abgelehnt");
    expect(input(el, "office").value).toBe("viel");
  });
});
describe("a Bürotag with office hours", () => {
  it("counts like a working day and names the office hours", async () => {
    const { el } = await mount(weekWith(WITH));
    expect(notes(el, "2026-12-09")).toContain("Bürotag");
    expect(notes(el, "2026-12-09")).toContain("Büro 6:00");
    expect(notes(el, "2026-12-09")).not.toContain("zählt nicht");
  });
  it("shows the difference to the target", async () => {
    const { el } = await mount(weekWith(WITH));
    expect(figures(el, "2026-12-09")).toBe("7:00 heute");
  });
  it("shows the difference of a past day", async () => {
    const week = weekWith({
      0: { absence: "buerotag", target_h: 7, worked_h: 5, office_h: 5 },
    });
    const { el } = await mount(week);
    expect(figures(el, "2026-12-07")).toBe("5:00 −2:00");
  });
  it("shows the stored hours and changes them", async () => {
    const { el, hass } = await mount(weekWith(WITH));
    expect(text(el)).toContain("Bürozeit 6:00 h");
    await press(el, "[data-action=office]");
    expect(input(el, "office").value).toBe("6:00");
    type(el, "office", "5:30");
    await press(el, "[data-action=save]");
    expect(calls(hass)).toEqual([
      ["set_office_hours", { date: "2026-12-09", hours: "5:30" }],
    ]);
  });
  it("removes the hours after a confirmation", async () => {
    const { el, hass } = await mount(weekWith(WITH));
    await press(el, "[data-action=office]");
    await press(el, "[data-action=remove]");
    expect(calls(hass)).toEqual([]);
    await press(el, "[data-action=confirm-remove]");
    expect(calls(hass)).toEqual([
      ["delete_office_hours", { date: "2026-12-09" }],
    ]);
  });
  it("keeps an entered 0 as entered", async () => {
    const week = weekWith({
      2: { absence: "buerotag", target_h: 7, worked_h: 0, office_h: 0 },
    });
    const { el } = await mount(week);
    expect(text(el)).toContain("Bürozeit 0:00 h");
    expect(notes(el, "2026-12-09")).not.toContain("zählt nicht");
  });
});
describe("other days", () => {
  it("have no office hours button", async () => {
    const { el } = await mount(weekWith({}));
    expect(q(el, "[data-action=office]")).toBeNull();
  });
  it("keep their plain absence labels", async () => {
    const { el } = await mount(weekWith({ 2: { absence: "urlaub" } }));
    expect(notes(el, "2026-12-09")).toBe("Urlaub");
  });
});
