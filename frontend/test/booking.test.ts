import { beforeEach, describe, expect, it } from "vitest";
import "../src/main";
import type { Hass, WeekData } from "../src/types";
import {
  WEEK,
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
const TYPE = "arbeitszeit/save_bookings";
function weekWith(
  days: Record<number, Record<string, unknown>>,
  over: Partial<WeekData> = {},
): WeekData {
  return {
    ...WEEK,
    days: [0, 1, 2, 3, 4, 5, 6].map((i) => day(i, days[i])),
    pending_breaks: [],
    ...over,
  };
}
const WORKED = {
  0: { worked_h: 7.25 },
  1: { worked_h: 6.5, booked_h: 6.5 },
  2: { worked_h: 2 },
};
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
  week: WeekData = weekWith(WORKED),
  answers: Record<string, unknown> = {},
) {
  const made = await mount(week, answers);
  await press(made.el, "[data-action=book-week]");
  return made;
}
const sent = (hass: FakeHass) =>
  hass.callWS.mock.calls
    .map((c) => c[0] as Record<string, unknown>)
    .filter((m) => m.type === TYPE);
const field = (el: HTMLElement, date: string) =>
  q(el, `[data-booking="${date}"] input`) as HTMLInputElement;
const rows = (el: HTMLElement) =>
  qa(el, "[data-booking]").map((r) => r.getAttribute("data-booking"));
const typeInto = (el: HTMLElement, date: string, value: string) => {
  const node = field(el, date);
  node.value = value;
  node.dispatchEvent(new Event("input", { bubbles: true }));
};
beforeEach(() => {
  document.body.innerHTML = "";
  history.replaceState(null, "", "/arbeitszeit");
});
describe("the week booking form", () => {
  it("is closed until the button is pressed", async () => {
    const { el } = await mount(weekWith(WORKED));
    expect(q(el, "arbeitszeit-week-booking")).toBeNull();
    await press(el, "[data-action=book-week]");
    expect(q(el, "arbeitszeit-week-booking")).not.toBeNull();
  });
  it("opens at once when the reminder links to it", async () => {
    const { el } = await mount(weekWith(WORKED), {}, "?book=1");
    expect(q(el, "arbeitszeit-week-booking")).not.toBeNull();
  });
  it("lists the days with recorded hours or a booking and leaves out the rest", async () => {
    const { el } = await open();
    expect(rows(el)).toEqual(["2026-12-07", "2026-12-08", "2026-12-09"]);
  });
  it("fills the fields with what is already booked", async () => {
    const { el } = await open();
    expect(field(el, "2026-12-07").value).toBe("");
    expect(field(el, "2026-12-08").value).toBe("6:30");
  });
  it("shows the recorded hours of each day", async () => {
    const { el } = await open();
    expect(t(q(el, '[data-booking="2026-12-07"]'))).toContain("7:15");
    expect(t(q(el, '[data-booking="2026-12-09"]'))).toContain("2:00");
  });
  it("keeps a booked day in the list although nothing was recorded", async () => {
    const week = weekWith({ 3: { booked_h: 4 } });
    const { el } = await open(week);
    expect(rows(el)).toEqual(["2026-12-10"]);
  });
  it("names the home part on a Bürotag", async () => {
    const week = weekWith({
      0: {
        absence: "buerotag",
        office_h: 6,
        worked_h: 8,
        target_h: 7,
        recorded_h: 2,
      },
    });
    const { el } = await open(week);
    expect(t(q(el, '[data-booking="2026-12-07"]'))).toContain("Bürotag");
    expect(t(q(el, '[data-booking="2026-12-07"]'))).toContain("2:00");
  });
  it("puts the unbooked days of last week at the top", async () => {
    const week = weekWith(WORKED, {
      unbooked_before: [
        { date: "2026-12-04", recorded_h: 3.5, buerotag: false },
      ],
    });
    const { el } = await open(week);
    expect(rows(el)[0]).toBe("2026-12-04");
    expect(t(q(el, '[data-booking="2026-12-04"]'))).toContain("3:30");
    expect(t(q(el, '[data-booking="2026-12-04"]'))).toContain("Vorwoche");
  });
});
describe("taking over the recorded hours", () => {
  it("fills all empty fields of finished days", async () => {
    const { el } = await open();
    await press(el, "[data-action=take-recorded]");
    expect(field(el, "2026-12-07").value).toBe("7:15");
  });
  it("leaves today empty while the day may still change", async () => {
    const { el } = await open();
    await press(el, "[data-action=take-recorded]");
    expect(field(el, "2026-12-09").value).toBe("");
  });
  it("does not overwrite booked or typed values", async () => {
    const { el } = await open();
    typeInto(el, "2026-12-07", "5:00");
    await settle(el);
    await press(el, "[data-action=take-recorded]");
    expect(field(el, "2026-12-07").value).toBe("5:00");
    expect(field(el, "2026-12-08").value).toBe("6:30");
  });
  it("also fills the days of last week", async () => {
    const week = weekWith(WORKED, {
      unbooked_before: [
        { date: "2026-12-04", recorded_h: 3.5, buerotag: false },
      ],
    });
    const { el } = await open(week);
    await press(el, "[data-action=take-recorded]");
    expect(field(el, "2026-12-04").value).toBe("3:30");
  });
  it("saves nothing by itself", async () => {
    const { el, hass } = await open();
    await press(el, "[data-action=take-recorded]");
    expect(sent(hass)).toEqual([]);
  });
});
describe("saving the week", () => {
  it("sends the changed days in one message with the value that was shown", async () => {
    const { el, hass } = await open();
    typeInto(el, "2026-12-07", "7:15");
    typeInto(el, "2026-12-08", "7");
    await settle(el);
    await press(el, "[data-action=save]");
    expect(sent(hass)).toEqual([
      {
        type: TYPE,
        bookings: [
          { date: "2026-12-07", hours: "7:15", shown: null },
          { date: "2026-12-08", hours: "7", shown: 390 },
        ],
      },
    ]);
  });
  it("sends days taken over from the recorded hours", async () => {
    const { el, hass } = await open();
    await press(el, "[data-action=take-recorded]");
    await press(el, "[data-action=save]");
    expect(sent(hass)[0].bookings).toEqual([
      { date: "2026-12-07", hours: "7:15", shown: null },
    ]);
  });
  it("sends an emptied field so that the booking is removed", async () => {
    const { el, hass } = await open();
    typeInto(el, "2026-12-08", "");
    await settle(el);
    await press(el, "[data-action=save]");
    expect(sent(hass)[0].bookings).toEqual([
      { date: "2026-12-08", hours: "", shown: 390 },
    ]);
  });
  it("closes with a confirmation after saving", async () => {
    const { el } = await open();
    typeInto(el, "2026-12-07", "7:15");
    await settle(el);
    await press(el, "[data-action=save]");
    await settle(el);
    expect(q(el, "arbeitszeit-week-booking")).toBeNull();
    expect(text(el)).toContain("Gespeichert");
  });
  it("says that nothing changed and sends nothing", async () => {
    const { el, hass } = await open();
    await press(el, "[data-action=save]");
    expect(sent(hass)).toEqual([]);
    expect(t(q(el, "[data-error]"))).toBe("Nichts geändert.");
  });
  it("refuses a text that is no hours before sending", async () => {
    const { el, hass } = await open();
    typeInto(el, "2026-12-07", "viel");
    await settle(el);
    await press(el, "[data-action=save]");
    expect(sent(hass)).toEqual([]);
    expect(t(q(el, "[data-error]"))).toContain("Montag");
  });
  it("refuses more than 24 hours before sending", async () => {
    const { el, hass } = await open();
    typeInto(el, "2026-12-07", "24:01");
    await settle(el);
    await press(el, "[data-action=save]");
    expect(sent(hass)).toEqual([]);
    expect(q(el, "[data-error]")).not.toBeNull();
  });
  it("shows the refusal of the backend and keeps what was typed", async () => {
    const hass = fakeHass(
      { "arbeitszeit/week": weekWith(WORKED) },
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
    typeInto(el, "2026-12-07", "7:15");
    await settle(el);
    await press(el, "[data-action=save]");
    expect(t(q(el, "[data-error]"))).toBe("Abgelehnt");
    expect(field(el, "2026-12-07").value).toBe("7:15");
  });
  it("closes without saving on cancel", async () => {
    const { el, hass } = await open();
    typeInto(el, "2026-12-07", "7:15");
    await settle(el);
    await press(el, "[data-action=cancel]");
    expect(q(el, "arbeitszeit-week-booking")).toBeNull();
    expect(sent(hass)).toEqual([]);
  });
});
describe("a value changed elsewhere meanwhile", () => {
  const conflicting = {
    [TYPE]: { conflicts: [{ date: "2026-12-08", stored: 450 }] },
  };
  async function clash() {
    const made = await open(weekWith(WORKED), conflicting);
    typeInto(made.el, "2026-12-08", "7:00");
    typeInto(made.el, "2026-12-07", "7:15");
    await settle(made.el);
    await press(made.el, "[data-action=save]");
    return made;
  }
  it("is named with both values and nothing closes", async () => {
    const { el } = await clash();
    const box = t(q(el, "[data-conflict]"));
    expect(box).toContain("Dienstag");
    expect(box).toContain("7:30");
    expect(box).toContain("7:00");
    expect(q(el, "arbeitszeit-week-booking")).not.toBeNull();
  });
  it("keeps my value by sending again with the stored one as shown", async () => {
    const { el, hass } = await clash();
    hass.callWS.mockClear();
    await press(el, "[data-action=keep-mine]");
    expect(sent(hass)).toEqual([
      {
        type: TYPE,
        bookings: [
          { date: "2026-12-07", hours: "7:15", shown: null },
          { date: "2026-12-08", hours: "7:00", shown: 450 },
        ],
      },
    ]);
  });
  it("takes the stored value and keeps the other days to save", async () => {
    const { el, hass } = await clash();
    await press(el, "[data-action=take-stored]");
    expect(q(el, "[data-conflict]")).toBeNull();
    hass.callWS.mockClear();
    await press(el, "[data-action=save]");
    expect(sent(hass)[0].bookings).toEqual([
      { date: "2026-12-07", hours: "7:15", shown: null },
    ]);
  });
});
describe("the layout", () => {
  it("shows the reading of what is typed", async () => {
    const { el } = await open();
    typeInto(el, "2026-12-07", "7,25");
    await settle(el);
    expect(t(q(el, '[data-booking="2026-12-07"] [data-preview]'))).toBe(
      "= 7:15 h",
    );
  });
});
describe("links with a query", () => {
  it("are handled once and removed from the address", async () => {
    const { el } = await mount(weekWith(WORKED), {}, "?book=1&csv=2026-11");
    expect(q(el, "arbeitszeit-week-booking")).not.toBeNull();
    expect(location.search).toBe("");
  });
  it("open the form again when the panel is already open", async () => {
    const { el } = await mount(weekWith(WORKED));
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
  it("do not reopen the menu after it was closed", async () => {
    const { el } = await mount(weekWith(WORKED), {}, "?csv=2026-11");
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

describe("a row that vanishes from the data while it is being edited", () => {
  const THU = "2026-12-04";
  const earlier = (
    rows: { date: string; recorded_h: number; buerotag: boolean }[],
  ) => weekWith(WORKED, { unbooked_before: rows });
  it("stays, is sent, and conflicts instead of losing what was typed", async () => {
    const week = earlier([{ date: THU, recorded_h: 6.2, buerotag: false }]);
    const { el, hass } = await open(week, {
      [TYPE]: { conflicts: [{ date: THU, stored: 330 }] },
    });
    typeInto(el, THU, "6:00");
    await settle(el);
    hass.callWS.mockImplementation(async (m: Record<string, unknown>) =>
      m.type === "arbeitszeit/week"
        ? structuredClone(earlier([]))
        : { conflicts: [{ date: THU, stored: 330 }] },
    );
    hass.changed();
    await settle(el);
    expect(rows(el)).toContain(THU);
    expect(field(el, THU).value).toBe("6:00");
    await press(el, "[data-action=save]");
    expect(sent(hass).at(-1)?.bookings).toEqual([
      { date: THU, hours: "6:00", shown: null },
    ]);
    expect(t(q(el, "[data-conflict]"))).toContain("5:30");
    expect(q(el, "arbeitszeit-week-booking")).not.toBeNull();
  });
});
describe("the rows of the form", () => {
  it("name a Bürotag of last week besides Vorwoche", async () => {
    const week = weekWith(WORKED, {
      unbooked_before: [
        { date: "2026-12-03", recorded_h: 1.5, buerotag: true },
        { date: "2026-12-04", recorded_h: 3.5, buerotag: false },
      ],
    });
    const { el } = await open(week);
    const thu = t(q(el, '[data-booking="2026-12-03"]'));
    expect(thu).toContain("Vorwoche");
    expect(thu).toContain("Bürotag, Homeoffice");
    expect(t(q(el, '[data-booking="2026-12-04"]'))).not.toContain("Bürotag");
  });
  it("give every field an accessible name with its day", async () => {
    const { el } = await open();
    for (const [date, name] of [
      ["2026-12-07", "Montag"],
      ["2026-12-08", "Dienstag"],
    ]) {
      const label = field(el, date).getAttribute("aria-label") ?? "";
      expect(label).toContain(name);
      expect(label).toContain(date.slice(8) + "." + date.slice(5, 7) + ".");
    }
  });
});
describe("the conflict button", () => {
  it("names the value it will save as it will be booked", async () => {
    const made = await open(weekWith(WORKED), {
      [TYPE]: { conflicts: [{ date: "2026-12-08", stored: 450 }] },
    });
    typeInto(made.el, "2026-12-08", "7,0");
    await settle(made.el);
    await press(made.el, "[data-action=save]");
    expect(t(q(made.el, "[data-action=keep-mine]"))).toContain("(7:00)");
  });
  it("says no booking when the field was emptied", async () => {
    const made = await open(weekWith(WORKED), {
      [TYPE]: { conflicts: [{ date: "2026-12-08", stored: 450 }] },
    });
    typeInto(made.el, "2026-12-08", "");
    await settle(made.el);
    await press(made.el, "[data-action=save]");
    expect(t(q(made.el, "[data-action=keep-mine]"))).toContain("keine Buchung");
  });
});
describe("focus", () => {
  const focused = (el: HTMLElement) =>
    (el.shadowRoot as ShadowRoot).activeElement?.getAttribute("data-action");
  it("returns to the button that opened the form after saving", async () => {
    const { el } = await open();
    typeInto(el, "2026-12-07", "7:15");
    await settle(el);
    await press(el, "[data-action=save]");
    expect(q(el, "arbeitszeit-week-booking")).toBeNull();
    expect(focused(el)).toBe("book-week");
  });
  it("returns to the button that opened the form after cancelling", async () => {
    const { el } = await open();
    await press(el, "[data-action=cancel]");
    expect(focused(el)).toBe("book-week");
  });
});
describe("refreshing and changing the week with the form open", () => {
  it("counts the form as typing and keeps the shown week", async () => {
    const { el, hass } = await open();
    typeInto(el, "2026-12-07", "7:15");
    await settle(el);
    hass.callWS.mockClear();
    hass.callWS.mockImplementationOnce(async () =>
      structuredClone({ ...weekWith(WORKED), week_start: "2026-12-14" }),
    );
    hass.changed();
    await settle(el);
    expect(field(el, "2026-12-07").value).toBe("7:15");
    expect(hass.callWS.mock.calls.at(-1)?.[0]).toEqual({
      type: "arbeitszeit/week",
      week_start: "2026-12-07",
    });
  });
  const nextWeek = (hass: FakeHass) =>
    hass.callWS.mockImplementation(async (m: Record<string, unknown>) =>
      m.type === "arbeitszeit/week"
        ? structuredClone({
            ...weekWith({}),
            week_start: "2026-12-14",
            week_end: "2026-12-20",
          })
        : {},
    );
  it("closes on a week change when nothing was typed", async () => {
    const { el, hass } = await open();
    nextWeek(hass);
    await press(el, "[data-action=next-week]");
    expect(q(el, "arbeitszeit-week-booking")).toBeNull();
  });
  it("stays open on a week change when something was typed", async () => {
    const { el, hass } = await open();
    typeInto(el, "2026-12-07", "7:15");
    await settle(el);
    nextWeek(hass);
    await press(el, "[data-action=next-week]");
    expect(q(el, "arbeitszeit-week-booking")).not.toBeNull();
    expect(field(el, "2026-12-07").value).toBe("7:15");
  });
});
describe("the navigation", () => {
  it("keeps the menu button with the booking button", async () => {
    const { el } = await mount(weekWith(WORKED));
    const book = q(el, "[data-action=book-week]")!;
    expect(q(el, "[data-action=menu]")!.parentElement).toBe(book.parentElement);
    expect(book.parentElement).not.toBe(q(el, ".weeknav"));
  });
});
describe("links with a query on a dashboard", () => {
  it("are left to the panel when a sessions card hears the change", async () => {
    history.replaceState(null, "", "/arbeitszeit?book=1&csv=2026-11");
    const card = document.createElement(
      "arbeitszeit-sessions",
    ) as HTMLElement & {
      hass?: Hass;
      setConfig(config: Record<string, unknown>): void;
      updateComplete: Promise<boolean>;
    };
    card.setConfig({ type: "custom:arbeitszeit-sessions" });
    card.hass = fakeHass();
    document.body.appendChild(card);
    await settle(card);
    window.dispatchEvent(new CustomEvent("location-changed"));
    await settle(card);
    expect(location.search).toBe("?book=1&csv=2026-11");
    const { el } = await mount(weekWith(WORKED), {}, "?book=1&csv=2026-11");
    expect(q(el, "arbeitszeit-week-booking")).not.toBeNull();
    expect(location.search).toBe("");
  });
});
