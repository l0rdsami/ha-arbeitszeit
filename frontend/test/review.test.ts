import { beforeEach, describe, expect, it, vi } from "vitest";
import "../src/main";
import type { Hass } from "../src/types";
import {
  SUMMARY,
  WEEK,
  day,
  fakeHass,
  input,
  openSession,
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
async function panel(
  over: Record<string, unknown> = {},
  answers: Record<string, unknown> = {},
  failing: Record<string, unknown> = {},
) {
  const hass = fakeHass(
    {
      "arbeitszeit/week": { ...WEEK, pending_breaks: [], ...over },
      ...answers,
    },
    failing,
  );
  return { el: await mount("arbeitszeit-panel", hass), hass };
}
const line = (el: El, selector: string) => t(q(el, selector)).trim();
const booking = (recorded_h: number, booked_h: number | null) => ({
  week_start: "2026-12-07",
  recorded_h,
  booked_h,
  before: null,
});
const totals = (over: Record<string, number> = {}) => ({
  worked_h: 14 + 5 / 60,
  credit_h: 0.75,
  estimated_h: 0,
  target_h: 14,
  ...over,
});
const call = (over: Record<string, unknown> = {}) => ({
  kind: "open",
  session_id: "n1",
  date: "2026-12-02",
  start_time: "23:33",
  end_time: "00:05",
  estimate_h: 0.5,
  form_handed_in: null,
  ...over,
});
const socket = (hass: FakeHass, type: string) =>
  hass.callWS.mock.calls.map(([m]) => m).filter((m) => m.type === type);

beforeEach(() => {
  document.body.innerHTML = "";
});

describe("the hours worked at home", () => {
  it.each([
    [null, "14:05 h gearbeitet · gebucht 0:00 · noch 14:05 h"],
    [14.5, "14:05 h gearbeitet · gebucht 14:30 · 0:25 h zu viel"],
    [14 + 5 / 60, "14:05 h gearbeitet · gebucht 14:05 · alles gebucht"],
  ])("lead the week, booked %s", async (booked, words) => {
    const { el } = await panel({
      booking: booking(14 + 5 / 60, booked),
      totals: totals(),
      total: undefined,
    });
    expect(line(el, "[data-booked]")).toBe(words);
  });
  it.each([
    [{}, "Mit Einsatz 14:50 von 14:00 h"],
    [
      { estimated_h: 0.75 },
      "Mit Einsatz 14:50 von 14:00 h · davon 0:45 h geschätzt",
    ],
    [{ credit_h: 0 }, "von 14:00 h Soll"],
    [{ target_h: 0 }, "Mit Einsatz 14:50 h"],
  ])("say the Einsatz below, %o", async (over, words) => {
    const { el } = await panel({ totals: totals(over) });
    expect(line(el, "[data-einsatz-part]")).toBe(words);
  });
  it("are a day's figure, with the Einsatz below it", async () => {
    const days = [...WEEK.days];
    days[1] = day(1, {
      worked_h: 3.5,
      einsatz_credit_h: 0.4,
      einsatz_estimated_h: 0.4,
    });
    const { el } = await panel({ days });
    const figures = line(el, '[data-day="2026-12-08"] .figures');
    expect(figures).toBe("3:30 + 0:24 h Einsatz geschätzt");
  });
  it("say how far the total reaches and name weeks booked too high", async () => {
    const { el } = await panel({
      total: {
        booked_h: 95.5,
        worked_h: 112 + 20 / 60,
        until: "2026-12-06",
        open_weeks: [{ week_start: "2026-11-30", open_h: 2 }],
        over_weeks: [{ week_start: "2026-11-23", over_h: 71 / 60 }],
      },
    });
    expect(line(el, "[data-total]")).toBe(
      "Insgesamt gebucht 95:30 von 112:20 h (bis 06.12.)",
    );
    expect(qa(el, "[data-open-week]").map((b) => t(b).trim())).toEqual([
      "30. November – 6. Dezember · noch 2:00 h ›",
      "23.–29. November · 1:11 h zu viel ›",
    ]);
  });
  it.each(["arbeitszeit-summary", "arbeitszeit-week"])(
    "lead %s too",
    async (tag) => {
      const figures = {
        worked_h: 14 + 5 / 60,
        credit_h: 0.75,
        estimated_h: 0.75,
        target_h: 14,
      };
      const hass = fakeHass({
        "arbeitszeit/summary": { ...SUMMARY, week: figures },
        "arbeitszeit/week": { ...WEEK, totals: figures },
      });
      const el = await mount(tag, hass);
      expect(text(el)).toContain("14:05 h gearbeitet");
      expect(text(el)).toContain(
        "Mit Einsatz 14:50 von 14:00 h · davon 0:45 h geschätzt",
      );
    },
  );
});

const CALLS = [
  call({ session_id: "n3", date: "2026-12-04" }),
  call({ session_id: "n2", date: "2026-12-03", form_handed_in: "2026-12-05" }),
  call({ session_id: "n1", date: "2026-12-02" }),
];
const ids = (el: El) =>
  qa(el, "[data-call]").map((b) => b.getAttribute("data-call"));
const unfold = (el: El) => press(el, "[data-action=calls]");

describe("open Einsätze", () => {
  it("take one line that unfolds, forms to hand in first", async () => {
    const { el } = await panel({ einsatz_questions: CALLS });
    expect(line(el, "[data-action=calls]")).toContain(
      "2 Formulare offen · 1 Gutschrift offen",
    );
    expect(ids(el)).toEqual([]);
    expect(q(el, '[data-field="credit-n1"]')).toBeNull();

    await unfold(el);

    expect(ids(el)).toEqual(["n1", "n3", "n2"]);
    expect(line(el, '[data-call="n2"]')).toContain(
      "Gutschrift offen seit 05.12.",
    );
    expect(q(el, '[data-field="credit-n1"]')).toBeNull();
  });
  it("show buttons and the hours field on the tapped row", async () => {
    const { el } = await panel({ einsatz_questions: CALLS });
    await unfold(el);
    await press(el, '[data-call="n1"] .head');
    expect(input(el, "credit-n1").placeholder).toBe("z. B. 1:30");
    expect(q(el, "[data-action=handed-in]")).not.toBeNull();
    expect(q(el, "[data-action=credit-none]")).not.toBeNull();
  });
  it("offer no hand-in step on an older backend", async () => {
    const old = call({ form_handed_in: undefined });
    const { el } = await panel({ einsatz_questions: [old] });
    expect(line(el, "[data-action=calls]")).toContain("1 Gutschrift offen");
    await unfold(el);
    await press(el, '[data-call="n1"] .head');
    expect(q(el, "[data-action=handed-in]")).toBeNull();
  });
  it("leave the unconfirmed ones among the questions", async () => {
    const late = call({ kind: "unconfirmed", session_id: "u1" });
    const { el } = await panel({ einsatz_questions: [...CALLS, late] });
    expect(q(el, '.questions [data-einsatz-question="u1"]')).not.toBeNull();
    expect(q(el, '.questions [data-einsatz-question="n1"]')).toBeNull();
  });
});

describe("undo", () => {
  const open = async () => {
    const found = await panel({ einsatz_questions: CALLS });
    await unfold(found.el);
    await press(found.el, '[data-call="n1"] .head');
    return found;
  };
  it.each([
    [
      "handed-in",
      "Abgegeben",
      { form_handed_in: "2026-12-09" },
      { clear_form_handed_in: true },
      { form_handed_in: "2026-12-09" },
    ],
    [
      "credit-none",
      "Nicht angerechnet",
      { no_credit: true },
      { no_credit: false },
      { no_credit: true, employer_minutes: null },
    ],
    [
      "save-credit",
      "1:30 h gespeichert",
      { employer_credit_hours: "1:30" },
      { clear_employer_credit: true, no_credit: false },
      { no_credit: false, employer_minutes: 90 },
    ],
  ])(
    "keeps the row after %s and puts it back",
    async (action, words, sent, back, shown) => {
      const { el, hass } = await open();
      if (action === "save-credit") {
        type(el, "credit-n1", "1:30");
        await settle(el);
      }
      await press(el, `[data-action=${action}]`);
      expect(hass.callService.mock.calls[0][2]).toEqual({
        session_id: "n1",
        ...sent,
      });
      expect(ids(el)[0]).toBe("n1");
      expect(line(el, '[data-call="n1"]')).toContain(words);

      await press(el, "[data-action=undo]");

      expect(socket(hass, "arbeitszeit/save_session")).toEqual([
        {
          type: "arbeitszeit/save_session",
          session_id: "n1",
          ...back,
          shown,
        },
      ]);
      expect(q(el, "[data-action=undo]")).toBeNull();
    },
  );
  it("says so and keeps things when someone changed it meanwhile", async () => {
    const { el } = await panel(
      { einsatz_questions: [call()] },
      {
        "arbeitszeit/save_session": {
          conflicts: [{ field: "no_credit", stored: false }],
        },
      },
    );
    await unfold(el);
    await press(el, '[data-call="n1"] .head');
    await press(el, "[data-action=credit-none]");
    await press(el, "[data-action=undo]");
    expect(text(el)).toContain("Inzwischen geändert");
  });
  it("is gone once the list is folded", async () => {
    const { el } = await open();
    await press(el, "[data-action=credit-none]");
    await unfold(el);
    await unfold(el);
    expect(q(el, "[data-action=undo]")).toBeNull();
  });
});

const OVERLAP = {
  sessions: [
    {
      id: "s1",
      kind: "work",
      date: "2026-12-07",
      start_time: "07:45",
      end_date: "2026-12-07",
      end_time: "11:50",
      running: false,
    },
  ],
};
async function addEntry(el: El, kind: string, start: string, end: string) {
  await press(el, '[data-day="2026-12-09"]');
  if (q(el, "[data-action=add]") === null)
    await press(el, '[data-day="2026-12-09"]');
  await press(el, "[data-action=add]");
  await press(el, `[data-action=add-${kind}]`);
  type(el, "start", start);
  type(el, "end", end);
  await settle(el);
  await press(el, "arbeitszeit-day-entry [data-action=save]");
}

describe("an Einsatz over recorded work", () => {
  it("names the sessions and waits for an answer", async () => {
    const { el, hass } = await panel({}, { "arbeitszeit/overlaps": OVERLAP });
    await addEntry(el, "einsatz", "10:00", "11:30");
    expect(line(el, "[data-overlap]")).toContain(
      "Arbeit Mo 07.12. 07:45–11:50",
    );
    expect(hass.callService).not.toHaveBeenCalled();
    expect(socket(hass, "arbeitszeit/overlaps")[0]).toEqual({
      type: "arbeitszeit/overlaps",
      kind: "einsatz",
      start: "2026-12-09 10:00:00",
      end: "2026-12-09 11:30:00",
    });
  });
  it.each([
    ["cut-work", true],
    ["keep-both", undefined],
  ])("saves after %s", async (answer, cut) => {
    const { el, hass } = await panel({}, { "arbeitszeit/overlaps": OVERLAP });
    await addEntry(el, "einsatz", "10:00", "11:30");
    await press(el, `[data-action=${answer}]`);
    expect(hass.callService.mock.calls[0][2].cut_work).toBe(cut);
  });
  it("saves nothing after Abbrechen", async () => {
    const { el, hass } = await panel({}, { "arbeitszeit/overlaps": OVERLAP });
    await addEntry(el, "einsatz", "10:00", "11:30");
    await press(el, "[data-action=keep-editing]");
    expect(hass.callService).not.toHaveBeenCalled();
    expect(q(el, "[data-overlap]")).toBeNull();
  });
  it("saves at once on an older backend", async () => {
    const { el, hass } = await panel(
      {},
      {},
      { "arbeitszeit/overlaps": { code: "unknown_command" } },
    );
    await addEntry(el, "einsatz", "10:00", "11:30");
    expect(hass.callService).toHaveBeenCalled();
  });
  it("is asked when a session is changed too", async () => {
    const { el, hass } = await panel({}, { "arbeitszeit/overlaps": OVERLAP });
    await openSession(el, "2026-12-08", "s3");
    type(el, "start", "11:00");
    await settle(el);
    await press(el, "arbeitszeit-session-editor [data-action=save]");
    expect(socket(hass, "arbeitszeit/save_session")).toEqual([]);
    await press(el, "[data-action=cut-work]");
    expect(socket(hass, "arbeitszeit/save_session")[0].cut_work).toBe(true);
  });
});

describe("a very long time", () => {
  it("is asked about once before it is saved", async () => {
    const { el, hass } = await panel();
    await addEntry(el, "work", "08:00", "07:00");
    expect(line(el, "[data-long]")).toContain("23:00 h");
    expect(hass.callService).not.toHaveBeenCalled();
    await press(el, "[data-action=save-long]");
    expect(hass.callService).toHaveBeenCalledTimes(1);
  });
  it("goes back to the start day when the end is after the start again", async () => {
    const days = [...WEEK.days];
    days[0] = day(0, {
      sessions: [session("s1", { end_time: "07:00", end_date: "2026-12-08" })],
    });
    const { el, hass } = await panel({ days });
    await openSession(el, "2026-12-07", "s1");
    type(el, "end", "16:00");
    await settle(el);
    await press(el, "arbeitszeit-session-editor [data-action=save]");
    expect(socket(hass, "arbeitszeit/save_session")[0].end).toBe(
      "2026-12-07 16:00:00",
    );
  });
});

describe("small things", () => {
  it("drop an error when the field is edited again", async () => {
    const { el } = await panel();
    await press(el, "[data-action=add]");
    await press(el, "[data-action=add-work]");
    await press(el, "arbeitszeit-day-entry [data-action=save]");
    expect(q(el, "arbeitszeit-day-entry [data-error]")).not.toBeNull();
    type(el, "start", "8");
    await settle(el);
    expect(q(el, "arbeitszeit-day-entry [data-error]")).toBeNull();
  });
  it("offer Trotzdem eintragen only with a conflict", async () => {
    const { el, hass } = await panel();
    await press(el, "[data-action=add]");
    await press(el, "[data-action=add-absence]");
    expect(q(el, "[data-field=force]")).toBeNull();
    hass.callService.mockRejectedValueOnce({
      translation_key: "absence_session_conflict",
      message: "Konflikt",
    });
    await press(el, "arbeitszeit-day-entry [data-action=save]");
    expect(q(el, "[data-field=force]")).not.toBeNull();
    expect(hass.callService.mock.calls[0][4]).toBe(false);
  });
  it("scroll the reminder's Öffnen to the field", async () => {
    const scrolled = vi.fn();
    Element.prototype.scrollIntoView = scrolled;
    history.replaceState(null, "", "/arbeitszeit?book=1");
    const { el } = await panel({ einsatz_questions: CALLS });
    await settle(el);
    const field = q(el, "arbeitszeit-week-booking input")!;
    expect(el.shadowRoot!.activeElement).toBe(field);
    expect(scrolled.mock.contexts).toContain(field);
    history.replaceState(null, "", "/");
  });
});
