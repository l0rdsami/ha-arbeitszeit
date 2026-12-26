import { beforeEach, describe, expect, it } from "vitest";
import "../src/main";
import type { Hass, WeekData } from "../src/types";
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
  hass?: Hass;
  setConfig?(config: Record<string, unknown>): void;
  updateComplete: Promise<boolean>;
};
async function mount(
  tag: string,
  hass: FakeHass,
  config: Record<string, unknown> = {},
) {
  const el = document.createElement(tag) as El;
  el.setConfig?.({ type: `custom:${tag}`, ...config });
  el.hass = hass;
  document.body.appendChild(el);
  await settle(el);
  return el;
}
const figures = (counted_h: number, target_h: number, counting = true) => ({
  today_figures: { counted_h, target_h, counting },
});
const answering = (more: Record<string, unknown>) =>
  fakeHass({
    "arbeitszeit/week": { ...WEEK, pending_breaks: [], ...more },
    "arbeitszeit/summary": { ...SUMMARY, ...more },
  });
const today = (el: El) => {
  const line = q(el, "[data-today]");
  return line && t(line).trim();
};
beforeEach(() => {
  document.body.innerHTML = "";
});
describe.each(["arbeitszeit-panel", "arbeitszeit-summary"])(
  "today in %s",
  (tag) => {
    it.each([
      [figures(5 + 20 / 60, 7), "Heute 5:20 h · noch 1:40 h"],
      [figures(0, 7), "Heute 0:00 h · noch 7:00 h"],
      [figures(7.2, 7), "Heute 7:12 h · +0:12 h"],
      [figures(7, 7), "Heute 7:00 h · ±0:00 h"],
      [figures(2, 0), "Heute 2:00 h · +2:00 h"],
      [figures(1.5, 0, false), "Heute 1:30 h"],
    ])("reads %o as %s", async (data, line) => {
      const el = await mount(tag, answering(data));
      expect(today(el)).toBe(line);
    });
    it("has no line on a free day without anything counted", async () => {
      const el = await mount(tag, answering(figures(0, 0)));
      expect(today(el)).toBeNull();
    });
  },
);
describe("today in the panel", () => {
  it("stays on today while another week is shown", async () => {
    const el = await mount(
      "arbeitszeit-panel",
      answering({
        week_start: "2026-11-30",
        week_end: "2026-12-06",
        ...figures(5, 7),
      }),
    );
    expect(today(el)).toBe("Heute 5:00 h · noch 2:00 h");
  });
});
describe("the overview card", () => {
  it("has no tile for today any more", async () => {
    const el = await mount("arbeitszeit-summary", fakeHass());
    expect(q(el, "[data-tile=today]")).toBeNull();
    expect(q(el, "[data-tile=week]")).not.toBeNull();
    expect(today(el)).toBe("Heute 4:00 h · noch 3:00 h");
  });
  it("switches the line off with show_today", async () => {
    const el = await mount("arbeitszeit-summary", fakeHass(), {
      show_today: false,
    });
    expect(today(el)).toBeNull();
  });
});

const weekWith = (days: Record<number, Record<string, unknown>>): WeekData => ({
  ...WEEK,
  days: [0, 1, 2, 3, 4, 5, 6].map((i) => day(i, days[i])),
  pending_breaks: [],
});
const panel = async (week: WeekData) => {
  const hass = fakeHass({ "arbeitszeit/week": week });
  const el = await mount("arbeitszeit-panel", hass);
  return { el, hass };
};
const calls = (hass: FakeHass) =>
  hass.callService.mock.calls.map((c) => [c[1], c[2]]);
async function openOffice(el: El, date: string) {
  const row = q(el, `[data-day="${date}"]`)!;
  if (row.getAttribute("aria-expanded") !== "true") row.click();
  await settle(el);
  await press(el, "[data-action=add]");
  return el;
}
describe("Bürozeit in the day menu", () => {
  it.each(["2026-12-07", "2026-12-09"])(
    "saves the hours of %s in one step",
    async (date) => {
      const { el, hass } = await panel(weekWith({}));
      const entry = await openOffice(el, date);
      await press(entry, "[data-action=add-office]");
      type(entry, "office", "6,5");
      await press(entry, "[data-action=save]");
      expect(calls(hass)).toEqual([
        ["set_office_hours", { date, hours: "6,5" }],
      ]);
    },
  );
  it("is not offered for a day after today", async () => {
    const { el } = await panel(weekWith({}));
    const entry = await openOffice(el, "2026-12-10");
    expect(q(entry, "[data-action=add-absence]")).not.toBeNull();
    expect(q(entry, "[data-action=add-office]")).toBeNull();
  });
  it("asks before replacing another absence and names it", async () => {
    const { el, hass } = await panel(weekWith({ 0: { absence: "urlaub" } }));
    const entry = await openOffice(el, "2026-12-07");
    await press(entry, "[data-action=add-office]");
    type(entry, "office", "6");
    await press(entry, "[data-action=save]");
    expect(calls(hass)).toEqual([]);
    expect(t(q(entry, "[data-replace]"))).toContain("Urlaub ersetzen?");
    await press(entry, "[data-action=confirm-replace]");
    expect(calls(hass)).toEqual([
      [
        "set_office_hours",
        { date: "2026-12-07", hours: "6", replaces: "urlaub" },
      ],
    ]);
  });
  it("replaces nothing when the question is declined", async () => {
    const { el, hass } = await panel(weekWith({ 0: { absence: "krank" } }));
    const entry = await openOffice(el, "2026-12-07");
    await press(entry, "[data-action=add-office]");
    type(entry, "office", "6");
    await press(entry, "[data-action=save]");
    await press(entry, "[data-action=cancel-replace]");
    expect(calls(hass)).toEqual([]);
    expect(q(entry, "[data-replace]")).toBeNull();
  });
  it("changes the hours of a Bürotag without asking", async () => {
    const { el, hass } = await panel(
      weekWith({ 0: { absence: "buerotag", office_h: 5, target_h: 7 } }),
    );
    const entry = await openOffice(el, "2026-12-07");
    await press(entry, "[data-action=add-office]");
    type(entry, "office", "6");
    await press(entry, "[data-action=save]");
    expect(calls(hass)).toEqual([
      ["set_office_hours", { date: "2026-12-07", hours: "6" }],
    ]);
  });
});

const PLANNED = [
  { kind: "urlaub", first: "2026-12-21", last: "2027-01-05", days: 10 },
  { kind: "krank", first: "2027-02-03", last: "2027-02-03", days: 1 },
];
const lines = (el: El) => qa(el, "[data-planned]").map((n) => t(n).trim());
describe("Geplant", () => {
  it("lists one line per range with its days, the year when it differs", async () => {
    const { el } = await panel({ ...weekWith({}), planned: PLANNED });
    expect(text(el)).toContain("Geplant");
    expect(lines(el)).toEqual([
      "Urlaub 21.12.–05.01.2027 · 10 Tage",
      "Krank 03.02.2027 · 1 Tag",
    ]);
  });
  it("is hidden while nothing is planned", async () => {
    const { el } = await panel(weekWith({}));
    expect(q(el, "[data-section=planned]")).toBeNull();
  });
  it("opens the week and the day of the beginning on a tap", async () => {
    const later: WeekData = {
      ...weekWith({}),
      week_start: "2026-12-21",
      week_end: "2026-12-27",
      planned: PLANNED,
      days: [14, 15, 16, 17, 18, 19, 20].map((i) => day(i)),
    };
    const { el, hass } = await panel({ ...weekWith({}), planned: PLANNED });
    hass.callWS.mockImplementation(async () => structuredClone(later));
    await press(el, "[data-planned='2026-12-21']");
    expect(hass.callWS.mock.calls.at(-1)![0]).toMatchObject({
      week_start: "2026-12-21",
    });
    expect(
      q(el, "[data-day='2026-12-21']")!.getAttribute("aria-expanded"),
    ).toBe("true");
  });
});

describe("against the backend of v1.1.1", () => {
  const strip = ({
    today_figures: _a,
    planned: _b,
    booking: _c,
    ...rest
  }: Record<string, unknown>) => rest;
  it.each(["arbeitszeit-panel", "arbeitszeit-summary"])(
    "keeps the start button in %s",
    async (tag) => {
      const hass = fakeHass({
        "arbeitszeit/week": strip(WEEK as never),
        "arbeitszeit/summary": strip(SUMMARY as never),
      });
      const el = await mount(tag, hass);
      expect(q(el, "[data-action=start], [data-action=stop]")).not.toBeNull();
      expect(today(el)).toBeNull();
      expect(q(el, "[data-section=planned]")).toBeNull();
      expect(q(el, "[data-action=book-week]")).toBeNull();
      expect(q(el, "[data-booked]")).toBeNull();
    },
  );
});
describe("a refresh while a planned range opens", () => {
  it("still opens the day of its beginning", async () => {
    const later: WeekData = {
      ...weekWith({}),
      week_start: "2026-12-21",
      week_end: "2026-12-27",
      planned: PLANNED,
      days: [14, 15, 16, 17, 18, 19, 20].map((i) => day(i)),
    };
    const { el, hass } = await panel({ ...weekWith({}), planned: PLANNED });
    const answers: (() => void)[] = [];
    hass.callWS.mockImplementation(
      () =>
        new Promise((done) => answers.push(() => done(structuredClone(later)))),
    );
    await press(el, "[data-planned='2026-12-21']");
    hass.changed();
    await settle(el);
    for (const answer of answers) {
      answer();
      await settle(el);
    }
    expect(
      q(el, "[data-day='2026-12-21']")!.getAttribute("aria-expanded"),
    ).toBe("true");
  });
});
describe("an absence that changes while the replace question is open", () => {
  async function asking() {
    const { el, hass } = await panel(weekWith({ 0: { absence: "urlaub" } }));
    await openOffice(el, "2026-12-07");
    await press(el, "[data-action=add-office]");
    type(el, "office", "6");
    await press(el, "[data-action=save]");
    const becomes = async (change: Record<string, unknown>) => {
      hass.callWS.mockImplementation(async () =>
        structuredClone(weekWith({ 0: change })),
      );
      hass.changed();
      await settle(el);
    };
    return { el, hass, becomes };
  }
  it("is asked about by its new name", async () => {
    const { el, hass, becomes } = await asking();
    await becomes({ absence: "krank" });
    expect(t(q(el, "[data-replace]"))).toContain("Krank ersetzen?");
    await press(el, "[data-action=confirm-replace]");
    expect(calls(hass)).toEqual([
      [
        "set_office_hours",
        { date: "2026-12-07", hours: "6", replaces: "krank" },
      ],
    ]);
  });
  it.each([null, "buerotag"])(
    "is no longer asked when it is %s",
    async (now) => {
      const { el, becomes } = await asking();
      await becomes({ absence: now });
      expect(q(el, "[data-replace]")).toBeNull();
    },
  );
  it("drops the refusal once the new name is there", async () => {
    const { el, hass, becomes } = await asking();
    hass.callService.mockRejectedValueOnce({ message: "Abgelehnt" });
    await press(el, "[data-action=confirm-replace]");
    expect(t(q(el, "[data-error]"))).toBe("Abgelehnt");
    await becomes({ absence: "krank" });
    expect(q(el, "[data-error]")).toBeNull();
    expect(t(q(el, "[data-replace]"))).toContain("Krank ersetzen?");
  });
});
