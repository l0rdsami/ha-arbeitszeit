import { beforeEach, describe, expect, it } from "vitest";
import "../src/main";
import type { Booking, Hass, WeekData } from "../src/types";
import {
  WEEK,
  coloured,
  day,
  fakeHass,
  press,
  q,
  qa,
  settle,
  t,
  text,
  type FakeHass,
} from "./fixtures";
type Panel = HTMLElement & { hass: Hass; updateComplete: Promise<boolean> };
const TYPE = "arbeitszeit/save_weeks";
const THIS = "2026-12-07";
const LAST = "2026-11-30";
const total = (over: Partial<Booking> = {}): Booking => ({
  week_start: THIS,
  recorded_h: 31 + 40 / 60,
  booked_h: null,
  before: null,
  ...over,
});
const open_last = (booked: number | null = null) => ({
  week_start: LAST,
  recorded_h: 30,
  booked_h: booked,
});
function weekWith(
  booking: Booking | undefined,
  days: Record<number, Record<string, unknown>> = {},
  over: Partial<WeekData> = {},
): WeekData {
  return {
    ...WEEK,
    days: [0, 1, 2, 3, 4, 5, 6].map((i) => day(i, days[i])),
    pending_breaks: [],
    booking,
    ...over,
  };
}
async function mount(
  week: WeekData,
  answers: Record<string, unknown> = {},
  search = "",
) {
  history.replaceState(null, "", `/arbeitszeit${search}`);
  const hass = fakeHass({ "arbeitszeit/week": week, ...answers });
  const el = document.createElement("arbeitszeit-panel") as Panel;
  el.hass = hass;
  document.body.appendChild(el);
  await settle(el);
  return { el, hass };
}
async function open(
  booking: Booking = total(),
  answers: Record<string, unknown> = {},
) {
  const made = await mount(weekWith(booking), answers);
  await press(made.el, "[data-action=book-week]");
  return made;
}
const sent = (hass: FakeHass) =>
  hass.callWS.mock.calls
    .map((c) => c[0] as Record<string, unknown>)
    .filter((m) => m.type === TYPE);
const field = (el: HTMLElement, week: string) =>
  q(el, `[data-booking="${week}"] input`) as HTMLInputElement;
const rows = (el: HTMLElement) =>
  qa(el, "[data-booking]").map((r) => r.getAttribute("data-booking"));
const typeInto = async (el: Panel, week: string, value: string) => {
  const node = field(el, week);
  node.value = value;
  node.dispatchEvent(new Event("input", { bubbles: true }));
  await settle(el);
};
const take = (week: string) =>
  `[data-booking="${week}"] [data-action=take-recorded]`;
const line = (el: HTMLElement) => q(el, "[data-booked]");
beforeEach(() => {
  document.body.innerHTML = "";
  history.replaceState(null, "", "/arbeitszeit");
});
describe("the booked line of the week", () => {
  const worked = "31:40 h gearbeitet";
  it.each([
    [28.25, `${worked} · gebucht 28:15 · noch 3:25 h zu buchen`],
    [33, `${worked} · gebucht 33:00 · 1:20 h zu viel`],
    [31 + 40 / 60, `${worked} · alles gebucht`],
  ])("says how %s h compare with the week", async (booked_h, words) => {
    const { el } = await mount(weekWith(total({ booked_h })));
    expect(t(line(el)).trim()).toBe(words);
  });
  it.each(["2026-12-09", "2026-12-14"])(
    "is there for a week without a booking, seen on %s",
    async (today) => {
      const { el } = await mount(weekWith(total(), {}, { today }));
      expect(t(line(el)).trim()).toBe(
        `${worked} · gebucht 0:00 · noch 31:40 h zu buchen`,
      );
    },
  );
  it.each([
    [null, "Nichts zu buchen"],
    [2, "0:00 h gearbeitet · gebucht 2:00 · 2:00 h zu viel"],
  ])(
    "says of a week without hours and %s h booked: %s",
    async (booked_h, words) => {
      const { el } = await mount(weekWith(total({ recorded_h: 0, booked_h })));
      expect(t(line(el)).trim()).toBe(words);
    },
  );
});
describe("the week booking form", () => {
  it("is closed until the button is pressed", async () => {
    const { el } = await mount(weekWith(total()));
    expect(q(el, "arbeitszeit-week-booking")).toBeNull();
    await press(el, "[data-action=book-week]");
    expect(q(el, "arbeitszeit-week-booking")).not.toBeNull();
  });
  it("opens at once when the reminder links to it", async () => {
    const { el } = await mount(weekWith(total()), {}, "?book=1");
    expect(q(el, "arbeitszeit-week-booking")).not.toBeNull();
  });
  it("is one empty number while nothing is stored", async () => {
    const { el } = await open();
    expect(rows(el)).toEqual([THIS]);
    expect(field(el, THIS).value).toBe("");
  });
  it("shows the stored total, not the recorded one", async () => {
    const { el } = await open(total({ booked_h: 28.25 }));
    expect(field(el, THIS).value).toBe("28:15");
  });
  it("fills one field with the recorded total on request", async () => {
    const { el, hass } = await open(total({ before: open_last(25) }));
    expect(t(q(el, take(THIS))).trim()).toBe("31:40 übernehmen");
    await press(el, take(THIS));
    expect(field(el, THIS).value).toBe("31:40");
    expect(field(el, LAST).value).toBe("25:00");
    await press(el, "[data-action=save]");
    expect(sent(hass)[0].weeks).toEqual([
      { date: THIS, hours: "31:40", shown: null },
    ]);
  });
  it.each([
    ["nothing is recorded", total({ recorded_h: 0 })],
    ["it is stored already", total({ booked_h: 31 + 40 / 60 })],
  ])("offers no filling when %s", async (_, booking) => {
    const { el } = await open(booking);
    expect(q(el, take(THIS))).toBeNull();
  });
  it("has a second field while hours are open in last week", async () => {
    const { el } = await open(total({ before: open_last(25) }));
    expect(rows(el)).toEqual([THIS, LAST]);
    expect(field(el, LAST).value).toBe("25:00");
    expect(t(q(el, take(LAST))).trim()).toBe("30:00 übernehmen");
    const last = t(q(el, `[data-booking="${LAST}"]`));
    expect(last).toContain("Vorwoche");
    expect(last).toContain("gebucht 25:00");
  });
  it("names each field with its week", async () => {
    const { el } = await open(total({ before: open_last() }));
    expect(field(el, LAST).getAttribute("aria-label")).toContain("30.11.");
    expect(field(el, THIS).getAttribute("aria-label")).toContain("07.12.");
  });
});
describe("saving the week", () => {
  it("sends both weeks in one message with what was stored", async () => {
    const { el, hass } = await open(total({ before: open_last(25) }));
    await press(el, take(THIS));
    await press(el, take(LAST));
    await press(el, "[data-action=save]");
    expect(sent(hass)).toEqual([
      {
        type: TYPE,
        weeks: [
          { date: THIS, hours: "31:40", shown: null },
          { date: LAST, hours: "30:00", shown: 1500 },
        ],
      },
    ]);
  });
  it("sends a changed number", async () => {
    const { el, hass } = await open(total({ booked_h: 28.25 }));
    await typeInto(el, THIS, "32,5");
    await press(el, "[data-action=save]");
    expect(sent(hass)[0].weeks).toEqual([
      { date: THIS, hours: "32,5", shown: 1695 },
    ]);
  });
  it("sends an emptied field so that the total is removed", async () => {
    const { el, hass } = await open(total({ booked_h: 28.25 }));
    await typeInto(el, THIS, "");
    await press(el, "[data-action=save]");
    expect(sent(hass)[0].weeks).toEqual([
      { date: THIS, hours: "", shown: 1695 },
    ]);
  });
  it("sends only this week when last week was left alone", async () => {
    const { el, hass } = await open(total({ before: open_last() }));
    await typeInto(el, THIS, "30");
    await press(el, "[data-action=save]");
    expect(sent(hass)[0].weeks).toEqual([
      { date: THIS, hours: "30", shown: null },
    ]);
  });
  it("closes with a confirmation after saving", async () => {
    const { el } = await open();
    await press(el, take(THIS));
    await press(el, "[data-action=save]");
    await settle(el);
    expect(q(el, "arbeitszeit-week-booking")).toBeNull();
    expect(text(el)).toContain("Gespeichert");
  });
  it.each([null, 28.25])(
    "just closes without a change when %s is stored",
    async (booked_h) => {
      const { el, hass } = await open(total({ booked_h, before: open_last() }));
      await press(el, "[data-action=save]");
      await settle(el);
      expect(sent(hass)).toEqual([]);
      expect(q(el, "arbeitszeit-week-booking")).toBeNull();
      expect(text(el)).not.toContain("Gespeichert");
    },
  );
  it.each(["viel", "168:01", "-1"])(
    "refuses %s before sending",
    async (bad) => {
      const { el, hass } = await open();
      await typeInto(el, THIS, bad);
      await press(el, "[data-action=save]");
      expect(sent(hass)).toEqual([]);
      expect(q(el, "[data-error]")).not.toBeNull();
    },
  );
  it("accepts 168 hours", async () => {
    const { el, hass } = await open();
    await typeInto(el, THIS, "168:00");
    await press(el, "[data-action=save]");
    expect(sent(hass)).toHaveLength(1);
  });
  it("shows the refusal of the backend and keeps what was typed", async () => {
    const hass = fakeHass(
      { "arbeitszeit/week": weekWith(total()) },
      {
        [TYPE]: {
          code: "service_validation_error",
          message: "Validation error: Abgelehnt",
        },
      },
    );
    const el = document.createElement("arbeitszeit-panel") as Panel;
    el.hass = hass;
    document.body.appendChild(el);
    await settle(el);
    await press(el, "[data-action=book-week]");
    await typeInto(el, THIS, "7:15");
    await press(el, "[data-action=save]");
    expect(t(q(el, "[data-error]"))).toBe("Abgelehnt");
    expect(field(el, THIS).value).toBe("7:15");
  });
  it("closes without saving on cancel", async () => {
    const { el, hass } = await open();
    await press(el, "[data-action=cancel]");
    expect(q(el, "arbeitszeit-week-booking")).toBeNull();
    expect(sent(hass)).toEqual([]);
  });
  it("keeps the number and what was stored when the week changed", async () => {
    const { el, hass } = await open();
    await press(el, take(THIS));
    hass.callWS.mockImplementation(async (m: Record<string, unknown>) =>
      m.type === "arbeitszeit/week"
        ? structuredClone(weekWith(total({ recorded_h: 33, booked_h: 20 })))
        : {},
    );
    hass.changed();
    await settle(el);
    expect(field(el, THIS).value).toBe("31:40");
    await press(el, "[data-action=save]");
    expect(sent(hass)[0].weeks).toEqual([
      { date: THIS, hours: "31:40", shown: null },
    ]);
  });
});
describe("two totals changed elsewhere", () => {
  const both = {
    [TYPE]: {
      conflicts: [
        { date: THIS, stored: 450 },
        { date: LAST, stored: 600 },
      ],
    },
  };
  async function clashes() {
    const made = await open(total({ before: open_last() }), both);
    await press(made.el, take(LAST));
    await typeInto(made.el, THIS, "31:00");
    await press(made.el, "[data-action=save]");
    made.hass.callWS.mockClear();
    return made;
  }
  const choose = (el: Panel, week: string, action: string) =>
    press(el, `[data-conflict="${week}"] [data-action=${action}]`);
  it.each([
    [THIS, "keep-mine", LAST, "take-stored"],
    [LAST, "take-stored", THIS, "keep-mine"],
  ])(
    "saves the kept one after %s %s and %s %s",
    async (first, one, second, two) => {
      const { el, hass } = await clashes();
      await choose(el, first, one);
      expect(sent(hass)).toEqual([]);
      expect(
        (el.shadowRoot!.activeElement as HTMLElement).dataset.conflict,
      ).toBe(second);
      await choose(el, second, two);
      expect(sent(hass).map((m) => m.weeks)).toEqual([
        [{ date: THIS, hours: "31:00", shown: 450 }],
      ]);
    },
  );
  it("saves nothing when both stored totals are taken", async () => {
    const { el, hass } = await clashes();
    await choose(el, THIS, "take-stored");
    await choose(el, LAST, "take-stored");
    expect(sent(hass)).toEqual([]);
    expect((el.shadowRoot!.activeElement as HTMLElement).dataset.action).toBe(
      "save",
    );
  });
  it("has one coloured button, on the total answered next", async () => {
    const { el } = await clashes();
    expect(coloured(el).map(t)).toEqual([expect.stringContaining("(31:00)")]);
    await choose(el, THIS, "keep-mine");
    expect(coloured(el).map(t)).toEqual([expect.stringContaining("(30:00)")]);
  });
});
describe("filling a field while another week is loading", () => {
  it("cancels the week change, as typing does", async () => {
    const { el, hass } = await open();
    const answers: (() => void)[] = [];
    hass.callWS.mockImplementation((m: Record<string, unknown>) => {
      const week =
        m.week_start === "2026-12-14"
          ? weekWith(
              total({ week_start: "2026-12-14" }),
              {},
              { week_start: "2026-12-14", week_end: "2026-12-20" },
            )
          : weekWith(total());
      return new Promise((done) =>
        answers.push(() => done(structuredClone(week))),
      );
    });
    await press(el, "[data-action=next-week]");
    await press(el, take(THIS));
    for (const answer of answers) {
      answer();
      await settle(el);
    }
    expect(text(el)).toContain("7.–13. Dezember");
    expect(field(el, THIS).value).toBe("31:40");
  });
});
describe("a total changed elsewhere meanwhile", () => {
  const conflicting = { [TYPE]: { conflicts: [{ date: THIS, stored: 450 }] } };
  async function clash(value = "31:00") {
    const made = await open(total({ before: open_last() }), conflicting);
    await press(made.el, take(LAST));
    await typeInto(made.el, THIS, value);
    await press(made.el, "[data-action=save]");
    return made;
  }
  it("is named with both values and nothing closes", async () => {
    const { el } = await clash("31,0");
    const box = t(q(el, "[data-conflict]"));
    expect(box).toContain("07.12.");
    expect(box).toContain("7:30");
    expect(box).toContain("(31:00)");
    expect(q(el, "arbeitszeit-week-booking")).not.toBeNull();
  });
  it("says no booking when the field was emptied", async () => {
    const { el } = await clash("");
    expect(t(q(el, "[data-action=keep-mine]"))).toContain("keine Buchung");
  });
  it("keeps my value by sending again with the stored one as shown", async () => {
    const { el, hass } = await clash();
    hass.callWS.mockClear();
    await press(el, "[data-action=keep-mine]");
    expect(sent(hass)[0].weeks).toEqual([
      { date: THIS, hours: "31:00", shown: 450 },
      { date: LAST, hours: "30:00", shown: null },
    ]);
  });
  it("takes the stored value and keeps last week to save", async () => {
    const { el, hass } = await clash();
    await press(el, "[data-action=take-stored]");
    expect(q(el, "[data-conflict]")).toBeNull();
    expect(field(el, THIS).value).toBe("7:30");
    hass.callWS.mockClear();
    await press(el, "[data-action=save]");
    expect(sent(hass)[0].weeks).toEqual([
      { date: LAST, hours: "30:00", shown: null },
    ]);
  });
});
describe("an older backend before the restart", () => {
  const old = () => {
    const week = weekWith(undefined, {
      0: { worked_h: 4, booked_h: 4, diff_h: 0, booked_note: "x" },
    });
    delete week.booking;
    return { ...week, unbooked_before: [] } as WeekData;
  };
  it("shows the week without the weekly booking", async () => {
    const { el } = await mount(old(), {}, "?book=1");
    expect(q(el, '[data-day="2026-12-07"]')).not.toBeNull();
    expect(q(el, "[data-action=book-week]")).toBeNull();
    expect(q(el, "arbeitszeit-week-booking")).toBeNull();
    expect(line(el)).toBeNull();
    expect(text(el)).not.toContain("Gebucht");
  });
  it("offers no day booking", async () => {
    const { el } = await mount(old());
    await press(el, "[data-action=add]");
    expect(q(el, "[data-action=add-booking]")).toBeNull();
  });
});
describe("links with a query", () => {
  it("are handled once and removed from the address", async () => {
    const { el } = await mount(weekWith(total()), {}, "?book=1&csv=2026-11");
    expect(q(el, "arbeitszeit-week-booking")).not.toBeNull();
    expect(location.search).toBe("");
  });
  it("open the form again when the panel is already open", async () => {
    const { el } = await mount(weekWith(total()));
    history.replaceState(null, "", "/arbeitszeit?book=1");
    window.dispatchEvent(
      new CustomEvent("location-changed", { detail: { replace: false } }),
    );
    await settle(el);
    expect(q(el, "arbeitszeit-week-booking")).not.toBeNull();
    await press(el, "[data-action=cancel]");
    window.dispatchEvent(new CustomEvent("location-changed"));
    await settle(el);
    expect(q(el, "arbeitszeit-week-booking")).toBeNull();
  });
  const EARLIER = "2026-11-23";
  const earlier = () =>
    weekWith(
      total({ week_start: EARLIER }),
      {},
      { week_start: EARLIER, week_end: "2026-11-29" },
    );
  async function onEarlierWeek() {
    const { el, hass } = await mount(earlier());
    hass.callWS.mockImplementation(async (m: Record<string, unknown>) =>
      structuredClone(m.week_start ? earlier() : weekWith(total())),
    );
    return { el, hass };
  }
  const followLink = async (el: Panel) => {
    history.replaceState(null, "", "/arbeitszeit?book=1");
    window.dispatchEvent(new CustomEvent("location-changed"));
    await settle(el);
    await settle(el);
  };
  it("open the form of the current week from an earlier one", async () => {
    const { el } = await onEarlierWeek();
    await followLink(el);
    expect(rows(el)).toEqual([THIS]);
  });
  it("replace an untouched form of the earlier week", async () => {
    const { el } = await onEarlierWeek();
    await press(el, "[data-action=book-week]");
    expect(rows(el)).toEqual([EARLIER]);
    await followLink(el);
    expect(rows(el)).toEqual([THIS]);
  });
  it("keep a form with input for the earlier week", async () => {
    const { el } = await onEarlierWeek();
    await press(el, "[data-action=book-week]");
    await typeInto(el, EARLIER, "5");
    await followLink(el);
    expect(rows(el)).toEqual([EARLIER]);
    expect(field(el, EARLIER).value).toBe("5");
  });
  async function staleSinceLastWeek() {
    const { el, hass } = await mount(
      weekWith(
        total({ week_start: EARLIER }),
        {},
        { week_start: EARLIER, week_end: "2026-11-29", today: "2026-11-27" },
      ),
    );
    await followLink(el);
    const refresh = async () => {
      hass.callWS.mockImplementation(async () =>
        structuredClone(weekWith(total({ booked_h: 20 }))),
      );
      hass.changed();
      await settle(el);
      await settle(el);
    };
    return { el, refresh };
  }
  it("show the current week's form after a stale panel refreshes", async () => {
    const { el, refresh } = await staleSinceLastWeek();
    await refresh();
    expect(rows(el)).toEqual([THIS]);
    expect(field(el, THIS).value).toBe("20:00");
  });
  it("do not reopen a form closed before the refresh", async () => {
    const { el, refresh } = await staleSinceLastWeek();
    await press(el, "[data-action=cancel]");
    await refresh();
    expect(q(el, "arbeitszeit-week-booking")).toBeNull();
  });
  it("do not reopen a form closed with the header button", async () => {
    const { el, refresh } = await staleSinceLastWeek();
    await press(el, "[data-action=book-week]");
    await refresh();
    expect(q(el, "arbeitszeit-week-booking")).toBeNull();
  });
  it("do not reopen the menu after it was closed", async () => {
    const { el } = await mount(weekWith(total()), {}, "?csv=2026-11");
    expect(q(el, "arbeitszeit-week-menu")).not.toBeNull();
    await press(el, "[data-action=menu]");
    window.dispatchEvent(new CustomEvent("location-changed"));
    await settle(el);
    expect(q(el, "arbeitszeit-week-menu")).toBeNull();
  });
});
describe("answering a break question", () => {
  it("moves the focus to the next open question", async () => {
    const week = weekWith(
      total(),
      { 0: { worked_h: 4 } },
      {
        pending_breaks: [
          {
            id: "b1",
            session_id: "s1",
            date: "2026-12-07",
            start_time: "10:00",
            end_time: "10:30",
          },
        ],
        einsatz_questions: [
          {
            kind: "unconfirmed",
            session_id: "e1",
            date: "2026-12-08",
            start_time: "19:00",
            end_time: "19:45",
          },
        ],
      },
    );
    const { el, hass } = await mount(week);
    hass.callWS.mockImplementation(async (m: Record<string, unknown>) =>
      m.type === "arbeitszeit/week"
        ? structuredClone({ ...week, pending_breaks: [] })
        : {},
    );
    await press(el, "[data-break] [data-action=deduct]");
    await settle(el);
    const active = (el.shadowRoot as ShadowRoot).activeElement;
    expect(active?.closest("[data-einsatz-question]")).not.toBeNull();
  });
});

describe("focus", () => {
  const focused = (el: HTMLElement) =>
    (el.shadowRoot as ShadowRoot).activeElement?.getAttribute("data-action");
  it("returns to the button that opened the form after saving", async () => {
    const { el } = await open();
    await press(el, take(THIS));
    await press(el, "[data-action=save]");
    await settle(el);
    expect(focused(el)).toBe("book-week");
  });
});

describe("the entries to make", () => {
  const LINES = [
    "Mo–Di: Ganztägige Mobilarbeit (14:00 h)",
    "Fr: Anteilige Mobilarbeit 8:35 h (Rest der Woche)",
  ];
  const EARLIER = ["Fr: Anteilige Mobilarbeit 2:00 h (Rest der Woche)"];
  const lines = (el: Panel, within: string) =>
    qa(el, `${within} [data-entries] li`).map((li) => t(li).trim());
  it("are listed below the week line and in the booking form", async () => {
    const booking = total({
      entries: LINES,
      before: { ...open_last(), entries: EARLIER },
    });
    const { el } = await mount(weekWith(booking));
    expect(lines(el, "")).toEqual(LINES);
    await press(el, "[data-action=book-week]");
    expect(lines(el, `[data-booking="${THIS}"]`)).toEqual(LINES);
    expect(lines(el, `[data-booking="${LAST}"]`)).toEqual(EARLIER);
    expect(lines(el, "")).toEqual([...LINES, ...EARLIER]);
  });
  it("are left out on an older backend", async () => {
    const { el } = await mount(weekWith(total()));
    expect(q(el, "[data-entries]")).toBeNull();
  });
  it("leave nothing to book when the backend says so", async () => {
    const booking = total({ booked_h: 31.5, open_h: 0 });
    const { el } = await mount(weekWith(booking));
    expect(t(line(el)).trim()).toMatch(/gearbeitet · alles gebucht$/);
  });
});

describe("the open booking form", () => {
  const refreshed = async (
    el: Panel,
    hass: FakeHass,
    week: WeekData,
    booking: Booking,
  ) => {
    week.booking = booking;
    hass.changed();
    await settle(el);
  };
  const started = async (first: Booking) => {
    const week = weekWith(first);
    const made = await mount(week);
    await press(made.el, "[data-action=book-week]");
    return { ...made, week };
  };
  const at_ten = () => total({ recorded_h: 2, entries: ["Mo: zwei"] });
  const later_on = () => total({ recorded_h: 6.5, entries: ["Mo: sechs"] });
  const entry = (el: Panel) =>
    t(q(el, `[data-booking="${THIS}"] [data-entries]`)).trim();

  it("follows the recorded hours and entries", async () => {
    const { el, hass, week } = await started(at_ten());
    await refreshed(el, hass, week, later_on());
    expect(t(q(el, take(THIS))).trim()).toBe("6:30 übernehmen");
    expect(entry(el)).toBe("Mo: sechs");
  });
  it("keeps what was typed and what it is compared with", async () => {
    const { el, hass, week } = await started(at_ten());
    await typeInto(el, THIS, "3:00");
    await refreshed(el, hass, week, total({ ...later_on(), booked_h: 5 }));
    expect(field(el, THIS).value).toBe("3:00");
    expect(entry(el)).toBe("Mo: sechs");
    await press(el, "arbeitszeit-week-booking [data-action=save]");
    expect(sent(hass)[0].weeks).toEqual([
      { date: THIS, hours: "3:00", shown: null },
    ]);
  });
  it("keeps a typed last week that was settled elsewhere", async () => {
    const before = { ...open_last(), entries: ["Fr: alt"] };
    const { el, hass, week } = await started(total({ before }));
    await typeInto(el, LAST, "29:00");
    await refreshed(el, hass, week, total());
    expect(field(el, LAST).value).toBe("29:00");
    const row = `[data-booking="${LAST}"]`;
    expect(q(el, take(LAST))).toBeNull();
    expect(q(el, `${row} [data-entries]`)).toBeNull();
    expect(t(q(el, row))).not.toContain("erfasst");
    await press(el, "arbeitszeit-week-booking [data-action=save]");
    expect(sent(hass)[0].weeks).toEqual([
      { date: LAST, hours: "29:00", shown: null },
    ]);
  });
  it("shows a booking made elsewhere in a field nobody touched", async () => {
    const { el, hass, week } = await started(at_ten());
    await refreshed(el, hass, week, total({ ...later_on(), booked_h: 5 }));
    expect(field(el, THIS).value).toBe("5:00");
  });
});
