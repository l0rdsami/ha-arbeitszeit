import { beforeEach, describe, expect, it } from "vitest";
import "../src/main";
import type { Hass } from "../src/types";
import {
  SUMMARY,
  WEEK,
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
    await press(el, "[data-einsatz-question=n1] [data-action=save-credit]");
    expect(hass.callService).toHaveBeenCalledExactlyOnceWith(
      "arbeitszeit",
      "edit_einsatz",
      { session_id: "n1", employer_credit_hours: typed },
    );
  });

  it("stores nothing while the field is empty", async () => {
    const { el, hass } = await panel({ einsatz_questions: [OPEN] });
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
