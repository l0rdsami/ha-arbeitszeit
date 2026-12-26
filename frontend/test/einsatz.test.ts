import { beforeEach, describe, expect, it } from "vitest";
import "../src/main";
import type { Hass } from "../src/types";
import {
  SUMMARY,
  WEEK,
  check,
  saves,
  day,
  fakeHass,
  input,
  press,
  q,
  qa,
  session,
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
async function mount(tag: string, hass: FakeHass) {
  const el = document.createElement(tag) as El;
  if (tag !== "arbeitszeit-panel") el.setConfig({ type: `custom:${tag}` });
  el.hass = hass;
  document.body.appendChild(el);
  await settle(el);
  return el;
}
async function panel(over: Record<string, unknown>) {
  const hass = fakeHass({
    "arbeitszeit/week": { ...WEEK, pending_breaks: [], ...over },
  });
  return { el: await mount("arbeitszeit-panel", hass), hass };
}
const OPEN = {
  kind: "open",
  session_id: "n1",
  date: "2026-12-02",
  start_time: "23:33",
  end_time: "00:05",
  estimate_h: 23 / 60,
};
const short = (week_start: string, open_h: number) => ({ week_start, open_h });
const total = (open_weeks: ReturnType<typeof short>[] = []) => ({
  booked_h: 120 + 10 / 60,
  worked_h: 123 + 35 / 60,
  open_weeks,
});
beforeEach(() => {
  document.body.innerHTML = "";
});

describe("an open Einsatz", () => {
  it("is asked with its date and marked estimate", async () => {
    const { el } = await panel({ einsatz_questions: [OPEN] });
    const line = t(q(el, "[data-einsatz-question=n1]"));
    expect(line).toContain("Einsatz Mi 02.12. 23:33–00:05 · Gutschrift offen");
    expect(line).toContain("geschätzt 0:23 h");
  });

  it.each(["0:45", "0"])("stores %s as the employer's hours", async (typed) => {
    const { el, hass } = await panel({ einsatz_questions: [OPEN] });
    type(el, "credit-n1", typed);
    await settle(el);
    await press(el, "[data-einsatz-question=n1] [data-action=save-credit]");
    expect(hass.callService).toHaveBeenCalledExactlyOnceWith(
      "arbeitszeit",
      "edit_einsatz",
      { session_id: "n1", employer_credit_hours: typed },
    );
  });

  it("stores nothing while the field is empty", async () => {
    const { el, hass } = await panel({ einsatz_questions: [OPEN] });
    const save = "[data-einsatz-question=n1] [data-action=save-credit]";
    expect((q(el, save) as HTMLButtonElement).disabled).toBe(true);
    type(el, "credit-n1", " ");
    await settle(el);
    expect((q(el, save) as HTMLButtonElement).disabled).toBe(true);
    await press(el, "[data-einsatz-question=n1] [data-action=save-credit]");
    expect(hass.callService).not.toHaveBeenCalled();
  });

  it("can be answered with not credited", async () => {
    const { el, hass } = await panel({ einsatz_questions: [OPEN] });
    await press(el, "[data-einsatz-question=n1] [data-action=credit-none]");
    expect(hass.callService).toHaveBeenCalledExactlyOnceWith(
      "arbeitszeit",
      "edit_einsatz",
      { session_id: "n1", no_credit: true },
    );
  });

  it("keeps what was typed across a reload", async () => {
    const { el, hass } = await panel({ einsatz_questions: [OPEN] });
    type(el, "credit-n1", "0:4");
    hass.changed();
    await settle(el);
    expect(input(el, "credit-n1").value).toBe("0:4");
  });

  it.each([
    ["is forgotten once it is stored", false, ""],
    ["stays after a refusal", true, "0:45"],
  ])("what was typed %s", async (_name, refused, left) => {
    const { el, hass } = await panel({ einsatz_questions: [OPEN] });
    if (refused) hass.callService.mockRejectedValueOnce(new Error("Abgelehnt"));
    type(el, "credit-n1", "0:45");
    await settle(el);
    await press(el, "[data-einsatz-question=n1] [data-action=save-credit]");
    expect(input(el, "credit-n1").value).toBe(left);
  });

  it("folds more than three, the oldest first, and says how many", async () => {
    const calls = ["10", "02", "08", "04", "06"].map((d) => ({
      ...OPEN,
      session_id: `n${d}`,
      date: `2026-12-${d}`,
    }));
    const { el } = await panel({ einsatz_questions: calls });
    const shown = () =>
      qa(el, "[data-einsatz-question]").map((n) => n.dataset.einsatzQuestion);
    expect(shown()).toEqual(["n02", "n04", "n06"]);
    expect(t(q(el, "[data-action=all-calls]")).trim()).toBe(
      "alle 5 Einsätze anzeigen",
    );
    await press(el, "[data-action=all-calls]");
    expect(shown()).toEqual(["n02", "n04", "n06", "n08", "n10"]);
  });

  it("never folds an unconfirmed one away", async () => {
    const calls = [1, 2, 3, 4].map((d) => ({ ...OPEN, session_id: `n${d}` }));
    const late = { ...OPEN, kind: "unconfirmed", session_id: "u9" };
    const { el } = await panel({ einsatz_questions: [...calls, late] });
    expect(q(el, "[data-einsatz-question=u9]")).not.toBeNull();
    expect(q(el, "[data-einsatz-question=n4]")).toBeNull();
  });

  it.each([
    [
      "1.3.0",
      { estimated: false, credited_h: 3, lasted_h: 3 },
      "angerechnet 3:00 h",
    ],
    [
      "1.3.0",
      { estimated: false, credited_h: 0, lasted_h: 1 },
      "angerechnet 0:00 von 1:00",
    ],
    [
      "1.3.0",
      { no_credit: true, credited_h: 0, lasted_h: 1 },
      "nicht angerechnet",
    ],
    [
      "1.1.1",
      { no_credit: true, credited_h: 0, lasted_h: 1 },
      "nicht angerechnet",
    ],
  ])("says at its entry how it was settled (%s)", async (_v, over, words) => {
    const call = session("s3", {
      kind: "einsatz",
      date: "2026-12-09",
      ...over,
    });
    const days = WEEK.days.map((d, i) =>
      i === 2 ? day(2, { sessions: [call] }) : d,
    );
    const { el } = await panel({ days });
    expect(t(q(el, "[data-session=s3]"))).toContain(words);
  });

  it.each([
    [{}, false, undefined],
    [{ credit: false }, false, true],
  ])(
    "is credited again by typing hours unless unticked: %o",
    async (_draft, ticked, sent) => {
      const call = session("s3", {
        kind: "einsatz",
        date: "2026-12-09",
        no_credit: true,
      });
      const days = WEEK.days.map((d, i) =>
        i === 2 ? day(2, { sessions: [call] }) : d,
      );
      const { el, hass } = await panel({ days });
      await press(el, "[data-session=s3]");
      type(el, "hours", "0:45");
      await settle(el);
      expect(input(el, "credit").checked).toBe(true);
      if (sent) {
        check(el, "credit", ticked);
        await settle(el);
      }
      await press(el, "[data-action=save]");
      const [saved] = saves(hass);
      expect(saved.employer_credit_hours).toBe("0:45");
      expect(saved.no_credit).toBe(!!sent);
    },
  );

  it("is credited again by retyping the hours already stored", async () => {
    const call = session("s3", {
      kind: "einsatz",
      date: "2026-12-09",
      no_credit: true,
      employer_minutes: 45,
    });
    const days = WEEK.days.map((d, i) =>
      i === 2 ? day(2, { sessions: [call] }) : d,
    );
    const { el, hass } = await panel({ days });
    await press(el, "[data-session=s3]");
    type(el, "hours", "0:45");
    await settle(el);
    expect(input(el, "credit").checked).toBe(true);
    await press(el, "[data-action=save]");
    expect(saves(hass)).toEqual([{ session_id: "s3", no_credit: false }]);
  });

  it.each([
    [true, "1:30 h (geschätzt) vom Einsatz"],
    [undefined, "1:30 h vom Einsatz"],
  ])(
    "marks hours carried from the day before: %s",
    async (estimated, words) => {
      const carried = [
        { date: "2026-12-08", start_time: "21:30", hours: 1.5, estimated },
      ];
      const days = WEEK.days.map((d, i) => (i === 2 ? day(2, { carried }) : d));
      const { el } = await panel({ days });
      expect(t(q(el, "[data-carried]"))).toContain(words);
    },
  );

  it("is not offered with the credit day question of an older backend", async () => {
    const old = { ...OPEN, kind: "credit_day" };
    const { el } = await panel({ einsatz_questions: [old] });
    expect(q(el, "[data-einsatz-question]")).toBeNull();
    expect(text(el)).not.toContain("Offene Fragen");
  });

  it("is marked as an estimate at its entry", async () => {
    const call = session("s3", {
      kind: "einsatz",
      date: "2026-12-09",
      estimated: true,
      open: true,
      credited_h: 23 / 60,
      lasted_h: 32 / 60,
      credit_date: null,
    });
    const days = WEEK.days.map((d, i) =>
      i === 2 ? day(2, { sessions: [call] }) : d,
    );
    const { el } = await panel({ days });
    expect(t(q(el, "[data-session=s3]"))).toContain("geschätzt 0:23 h");
    await press(el, "[data-session=s3]");
    expect(text(el)).not.toContain("Anrechnungstag");
  });
});

describe("the week against its target", () => {
  const totals = (over: Record<string, number>) => ({
    totals: { worked_h: 30 + 10 / 60, credit_h: 1.5, target_h: 35, ...over },
  });

  it.each([
    [1.5, "davon Einsatz 1:30 h (geschätzt)"],
    [0, "davon Einsatz 1:30 h"],
  ])("names the Einsatz part, estimated %s", async (estimated_h, words) => {
    const { el } = await panel(totals({ estimated_h }));
    expect(t(q(el, ".totals"))).toContain("31:40 von 35:00 h");
    expect(t(q(el, "[data-einsatz-part]")).trim()).toBe(words);
  });

  it("says nothing about Einsatz when there is none", async () => {
    const { el } = await panel(totals({ credit_h: 0 }));
    expect(q(el, "[data-einsatz-part]")).toBeNull();
  });

  it("shows only the hours without a target", async () => {
    const { el } = await panel(totals({ target_h: 0 }));
    expect(t(q(el, ".totals"))).toContain("31:40 h");
    expect(t(q(el, ".totals"))).not.toContain("von 0:00");
  });

  it.each(["arbeitszeit-summary", "arbeitszeit-week"])(
    "is shown the same way on %s",
    async (tag) => {
      const figures = { worked_h: 2, credit_h: 1, target_h: 0 };
      const week = { ...figures, estimated_h: 1 };
      const hass = fakeHass({
        "arbeitszeit/summary": { ...SUMMARY, week },
        "arbeitszeit/week": { ...WEEK, totals: week },
      });
      const el = await mount(tag, hass);
      expect(text(el)).toContain("davon Einsatz 1:00 h (geschätzt)");
      expect(text(el)).not.toContain("von 0:00");
    },
  );
});

describe("the total", () => {
  const weeks = [
    short("2026-11-09", 1),
    short("2026-11-16", 0.5),
    short("2026-11-23", 2),
    short("2026-11-30", 3 + 25 / 60),
  ];

  it("compares what is booked with what was worked", async () => {
    const { el } = await panel({ total: total() });
    expect(t(q(el, "[data-total]")).trim()).toBe(
      "Insgesamt gebucht 120:10 von 123:35 h",
    );
    expect(qa(el, "[data-open-week]")).toHaveLength(0);
  });

  it("lists three open weeks and folds the rest away", async () => {
    const { el } = await panel({ total: total(weeks) });
    expect(qa(el, "[data-open-week]")).toHaveLength(3);
    expect(t(q(el, "[data-open-week]"))).toContain("noch 1:00 h");
    await press(el, "[data-action=all-weeks]");
    expect(qa(el, "[data-open-week]")).toHaveLength(4);
  });

  it("opens the tapped week with its booking form", async () => {
    const { el, hass } = await panel({ total: total(weeks.slice(3)) });
    hass.callWS.mockResolvedValue({
      ...WEEK,
      week_start: "2026-11-30",
      week_end: "2026-12-06",
      pending_breaks: [],
      booking: {
        week_start: "2026-11-30",
        recorded_h: 3.5,
        booked_h: null,
        before: null,
      },
    });
    await press(el, "[data-open-week='2026-11-30']");
    expect(hass.callWS).toHaveBeenCalledWith({
      type: "arbeitszeit/week",
      week_start: "2026-11-30",
    });
    expect(q(el, "arbeitszeit-week-booking")).not.toBeNull();
  });

  it("shows that its weeks can be tapped", async () => {
    const { el } = await panel({ total: total(weeks.slice(3)) });
    expect(t(q(el, "[data-open-week] [aria-hidden]")).trim()).toBe("›");
  });

  it("opens a week even while something typed is unsaved", async () => {
    const { el, hass } = await panel({ total: total(weeks.slice(3)) });
    await press(el, "[data-day='2026-12-09']");
    await press(el, "[data-day='2026-12-09']");
    await press(el, "[data-action=add]");
    await press(el, "[data-action=add-work]");
    type(el, "start", "8:00");
    hass.callWS.mockClear();
    await press(el, "[data-open-week='2026-11-30']");
    expect(hass.callWS).toHaveBeenCalledWith({
      type: "arbeitszeit/week",
      week_start: "2026-11-30",
    });
  });

  it("opens the booking form of the week already shown", async () => {
    const { el } = await panel({ total: total([short("2026-12-07", 1)]) });
    await press(el, "[data-open-week='2026-12-07']");
    expect(q(el, "arbeitszeit-week-booking")).not.toBeNull();
  });

  it("is left out where the backend does not send it", async () => {
    const { el } = await panel({ total: undefined, to_enter_h: 3 });
    expect(q(el, "[data-total]")).toBeNull();
    expect(text(el)).not.toMatch(/eingetragen|einzutragen/);
  });
});

describe("today's line", () => {
  it.each([
    [hours(5, 20), "Heute 5:20 h · noch 1:40 h"],
    [hours(7, 12), "Heute 7:12 h"],
  ])("with %s counted", async (counted_h, words) => {
    const today_figures = { counted_h, target_h: 7, counting: true };
    const { el } = await panel({ today_figures });
    expect(t(q(el, "[data-today]")).trim()).toBe(words);
  });
});

function hours(h: number, m: number) {
  return h + m / 60;
}
