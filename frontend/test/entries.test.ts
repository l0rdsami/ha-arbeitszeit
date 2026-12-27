import { beforeEach, describe, expect, it } from "vitest";
import "../src/main";
import type { Hass } from "../src/types";
import {
  WEEK,
  day,
  fakeHass,
  press,
  q,
  settle,
  t,
  text,
  type FakeHass,
} from "./fixtures";
type El = HTMLElement & {
  hass: Hass;
  updateComplete: Promise<boolean>;
};
async function mount(tag: string, hass: FakeHass) {
  const el = document.createElement(tag) as El;
  el.hass = hass;
  document.body.appendChild(el);
  await settle(el);
  return el;
}
const panel = (week: Record<string, unknown>) =>
  mount("arbeitszeit-panel", fakeHass({ "arbeitszeit/week": week }));
const hours = (h: number, m = 0) => h + m / 60;
const WORKED = {
  ...WEEK,
  pending_breaks: [],
  days: [0, 1, 2, 3, 4, 5, 6].map((i) =>
    day(i, i < 2 ? { worked_h: hours(8) } : i === 2 ? { worked_h: 3 } : {}),
  ),
  totals: { worked_h: hours(31, 40), credit_h: 0, target_h: 35 },
  booking: {
    week_start: "2026-12-07",
    recorded_h: hours(31, 40),
    open_h: hours(3, 25),
    entries: [],
    booked_h: hours(28, 15),
    before: null,
  },
};
beforeEach(() => {
  document.body.innerHTML = "";
});

describe("the week in the panel", () => {
  it("compares the hours with the target and what is booked", async () => {
    const el = await panel(WORKED);
    expect(t(q(el, ".totals"))).toContain("von 35:00 h Soll");
    expect(t(q(el, "[data-booked]"))).toContain(
      "31:40 h gearbeitet · gebucht 28:15 · noch 3:25 h zu buchen",
    );
  });

  it("has no Saldo, difference or correction anywhere", async () => {
    const el = await panel(WORKED);
    await press(el, "[data-action=menu]");
    const menu = q(el, "arbeitszeit-week-menu")!.textContent!;
    expect(text(el) + menu).not.toMatch(/Saldo|Differenz|Korrektur/);
    expect(menu).toContain("CSV");
  });
});

describe("a day row", () => {
  it.each(["2026-12-07", "2026-12-09"])(
    "shows only the hours of %s",
    async (date) => {
      const el = await panel(WORKED);
      const figures = t(q(el, `[data-day="${date}"] .figures strong`)).trim();
      expect(figures).toBe(date === "2026-12-07" ? "8:00" : "3:00");
      expect(t(q(el, `[data-day="${date}"]`))).not.toContain("noch");
    },
  );

  it("shows only the hours on a Bürotag, which has no office hours", async () => {
    const days = WORKED.days.map((d, i) =>
      i === 0 ? { ...d, absence: "buerotag", target_h: 0 } : d,
    );
    const el = await panel({ ...WORKED, days });
    const row = q(el, '[data-day="2026-12-07"]')!;
    expect(t(row.querySelector(".notes"))).toBe("Bürotag");
    await press(el, '[data-day="2026-12-07"]');
    const entry = () => t(q(el, "arbeitszeit-day-entry"));
    expect(entry()).not.toMatch(/Bürozeit/);
    await press(el, "[data-action=add]");
    expect(entry()).toContain("Abwesenheit oder Bürotag");
    expect(entry()).not.toMatch(/Bürozeit/);
  });
});
