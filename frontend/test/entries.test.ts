import { beforeEach, describe, expect, it } from "vitest";
import "../src/main";
import type { Hass } from "../src/types";
import {
  SUMMARY,
  WEEK,
  day,
  fakeHass,
  press,
  q,
  qa,
  settle,
  t,
  text,
  type,
  type FakeHass,
} from "./fixtures";
type El = HTMLElement & {
  hass: Hass;
  setConfig(config: Record<string, unknown>): void;
  updateComplete: Promise<boolean>;
};
async function mount(
  tag: string,
  hass: FakeHass,
  config: Record<string, unknown> = {},
) {
  const el = document.createElement(tag) as El;
  if (tag !== "arbeitszeit-panel")
    el.setConfig({ type: `custom:${tag}`, ...config });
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
    booked_h: hours(28, 15),
    before: null,
  },
};
beforeEach(() => {
  document.body.innerHTML = "";
});

describe("the week in the panel", () => {
  it("compares the hours with the target and what is entered", async () => {
    const el = await panel(WORKED);
    expect(t(q(el, ".totals"))).toContain("31:40 von 35:00 h");
    expect(t(q(el, "[data-booked]"))).toContain(
      "Gebucht 28:15 von 31:40 · noch 3:25 h",
    );
  });

  it.each([
    [hours(3, 25), "Insgesamt noch 3:25 h einzutragen"],
    [-hours(0, 25), "0:25 h zu viel eingetragen"],
    [0, "Alles eingetragen"],
  ])("says what is left to enter overall: %s", async (to_enter_h, words) => {
    const el = await panel({ ...WORKED, to_enter_h });
    expect(t(q(el, "[data-to-enter]")).trim()).toBe(words);
  });

  it("says it only in the current week", async () => {
    const el = await panel({ ...WORKED, today: "2026-12-16" });
    expect(q(el, "[data-to-enter]")).toBeNull();
    expect(t(q(el, ".totals"))).toContain("31:40 von 35:00 h");
    expect(t(q(el, ".totals"))).not.toContain("Differenz");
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

describe("the cards", () => {
  it("show the week against its target and no Saldo, even if configured", async () => {
    const hass = fakeHass({
      "arbeitszeit/summary": {
        ...SUMMARY,
        week: { worked_h: hours(31, 40), credit_h: 0, target_h: 35 },
      },
    });
    const el = await mount("arbeitszeit-summary", hass, { show_balance: true });
    expect(t(q(el, "[data-tile=week]"))).toContain("31:40 von 35:00 h");
    expect(q(el, "[data-tile=balance]")).toBeNull();
    expect(text(el)).not.toContain("Saldo");
  });

  it.each([true, false])(
    "count Einsatz credit in the week card total with show_einsatz=%s",
    async (show_einsatz) => {
      const el = await mount("arbeitszeit-week", fakeHass(), { show_einsatz });
      expect(t(q(el, ".head"))).toContain("8:15 von 35:00 h");
      expect(t(q(el, "[data-day=2026-12-08]"))).toContain("4:15");
      expect(qa(el, "[data-target]")).toHaveLength(0);
    },
  );
});

const V111_DAY = {
  office_h: null,
  recorded_h: 0,
  booked_h: null,
  diff_h: null,
  before_start: false,
  booked_note: null,
  corrections: [],
};
const without = (from: object, ...keys: string[]) =>
  Object.fromEntries(
    Object.entries(from).filter(([key]) => !keys.includes(key)),
  );
function older(version: "1.1.1" | "1.2.0") {
  const { booking } = WEEK;
  const base = without(WEEK, "to_enter_h", "booking");
  const figures = { worked_h: 7.5, credit_h: 0.75, target_h: 35 };
  const week = {
    ...base,
    balance_h: 3.5,
    balance_start: { date: "2026-12-01", hours: 0 },
    corrections: [],
    totals: { ...figures, delta_h: -26.75 },
    difference_h: -26.75,
    days: WEEK.days.map((d, i) => ({
      ...V111_DAY,
      ...d,
      ...(i === 2 && { absence: "buerotag", office_h: 6, worked_h: 6 }),
    })),
    pending_breaks: [],
  };
  const summary = {
    ...SUMMARY,
    today: { ...SUMMARY.today, delta_h: -3 },
    week: { ...figures, delta_h: -26.75 },
    balance_h: 3.5,
    balance_incl_today_h: 0.5,
  };
  if (version === "1.2.0") return { week: { ...week, booking }, summary };
  const oldWeek = without(week, "today_figures", "planned");
  const oldSummary = without(summary, "today_figures");
  return {
    week: { ...oldWeek, unbooked_before: [] },
    summary: oldSummary,
  };
}

describe.each(["1.1.1", "1.2.0"] as const)(
  "the new panel on the backend of v%s",
  (version) => {
    const backend = () => {
      const { week, summary } = older(version);
      return fakeHass({
        "arbeitszeit/week": week,
        "arbeitszeit/summary": summary,
      });
    };

    it("shows the week and starts the clock", async () => {
      const hass = backend();
      const el = await mount("arbeitszeit-panel", hass);
      expect(t(q(el, ".totals"))).toContain("8:15 von 35:00 h");
      expect(q(el, "[data-to-enter]")).toBeNull();
      expect(text(el)).not.toMatch(/Saldo|Differenz|undefined|NaN/);
      expect(t(q(el, '[data-day="2026-12-09"] .figures strong')).trim()).toBe(
        "6:00",
      );
      await press(el, "[data-action=start]");
      expect(hass.callWS).toHaveBeenCalledWith({
        type: "arbeitszeit/start_stop",
        action: "start",
        shown: "t0",
      });
    });

    it("adds a session as before", async () => {
      const hass = backend();
      const el = await mount("arbeitszeit-panel", hass);
      await press(el, "[data-action=add]");
      await press(el, "[data-action=add-work]");
      type(el, "start", "08:00");
      type(el, "end", "09:00");
      await press(el, "[data-action=save]");
      expect(hass.callService).toHaveBeenCalledWith(
        "arbeitszeit",
        "add_session",
        { date: "2026-12-09", start: "08:00", end: "09:00", kind: "work" },
      );
    });

    it("shows the summary card without the Saldo", async () => {
      const el = await mount("arbeitszeit-summary", backend());
      expect(t(q(el, "[data-tile=week]"))).toContain("8:15 von 35:00 h");
      expect(text(el)).not.toMatch(/Saldo|undefined|NaN/);
    });

    it("offers weekly booking only where the backend has it", async () => {
      const el = await mount("arbeitszeit-panel", backend());
      expect(q(el, "[data-action=book-week]") !== null).toBe(
        version === "1.2.0",
      );
    });
  },
);
