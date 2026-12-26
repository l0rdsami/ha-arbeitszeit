import { beforeEach, describe, expect, it } from "vitest";
import "../src/main";
import type { Hass, WeekData } from "../src/types";
import {
  WEEK,
  check,
  click,
  day,
  fakeHass,
  input,
  openSession,
  press,
  q,
  qa,
  saves,
  shownOf,
  session,
  settle,
  t,
  text,
  type,
  type FakeHass,
} from "./fixtures";
type Panel = HTMLElement & { hass: Hass; updateComplete: Promise<boolean> };
const REFUSED = {
  code: "service_validation_error",
  message: "Validation error: Abgelehnt",
};
const brk = (id: string, status: string, start: string, end: string) => ({
  id,
  status,
  start_time: start,
  end_time: end,
});
const call = (id: string, over: Record<string, unknown> = {}) =>
  session(id, {
    kind: "einsatz",
    date: "2026-12-08",
    start_time: "21:30",
    end_time: "22:30",
    crosses_cutoff: true,
    credit_question: true,
    ...over,
  });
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
async function mount(week: WeekData = WEEK) {
  const hass = fakeHass({ "arbeitszeit/week": week });
  const el = document.createElement("arbeitszeit-panel") as Panel;
  el.hass = hass;
  document.body.appendChild(el);
  await settle(el);
  return { el, hass };
}
const calls = (hass: FakeHass) =>
  hass.callService.mock.calls.map((c) => [c[1], c[2]]);
const style = (el: HTMLElement, selector: string) => {
  const node = q(el, selector)!;
  expect(node, selector).not.toBeNull();
  return [node.style.left, node.style.width].map((v) =>
    Number(parseFloat(v).toFixed(2)),
  );
};
beforeEach(() => {
  document.body.innerHTML = "";
});
const block = (
  id: string,
  from: number,
  to: number,
  over: Record<string, unknown> = {},
) => ({
  session_id: id,
  kind: "work",
  confirmed: true,
  date: "2026-12-07",
  start_time: "08:00",
  from,
  to,
  gaps: [],
  ...over,
});
describe("the timeline", () => {
  it("places blocks and gaps on an axis from 6 to 24", async () => {
    const gaps = [{ break_id: "x", from: 540, to: 570 }];
    const { el } = await mount(
      weekWith({ 0: { blocks: [block("a", 480, 720, { gaps })] } }),
    );
    expect(style(el, "[data-block=a]")).toEqual([11.11, 22.22]);
    expect(style(el, "[data-gap=x]")).toEqual([16.67, 2.78]);
  });
  it("draws the rest of a night on the next day and says where it is from", async () => {
    const late = { start_time: "23:00" };
    const { el } = await mount(
      weekWith({
        0: { blocks: [block("n", 1380, 1440, late)] },
        1: { blocks: [block("n", 0, 30, late)] },
      }),
    );
    expect(style(el, '[data-day="2026-12-07"] [data-block=n]')).toEqual([
      95.83, 4.17,
    ]);
    expect(style(el, '[data-day="2026-12-08"] [data-block=n]')).toEqual([
      0, 2.08,
    ]);
    expect(t(q(el, '[data-day="2026-12-08"]'))).toContain(
      "Arbeit von Montag, 23:00 Uhr",
    );
    expect(t(q(el, '[data-day="2026-12-07"]'))).not.toContain("von Montag");
    expect(q(el, "[data-midnight]")).toBeNull();
  });
  it("widens the axis to the left for an early start", async () => {
    const { el } = await mount(
      weekWith({ 0: { blocks: [block("a", 300, 720)] } }),
    );
    expect(style(el, "[data-block=a]")).toEqual([0, 36.84]);
  });
});
describe("the day rows", () => {
  it("shows credited time, difference, absence and booked hours", async () => {
    const { el } = await mount(
      weekWith({
        0: { worked_h: 5, einsatz_credit_h: 1, booked_h: 6.25, diff_h: 0.25 },
        1: { absence: "urlaub", target_h: 0 },
        2: { worked_h: 2 },
      }),
    );
    const monday = t(q(el, '[data-day="2026-12-07"]'));
    expect(monday).toContain("Mo 7.");
    expect(monday).toContain("6:00");
    expect(monday).toContain("−1:00");
    expect(monday).toContain("Gebucht 6:15 (+0:15)");
    expect(t(q(el, '[data-day="2026-12-08"]'))).toContain("Urlaub");
    const today = t(q(el, '[data-day="2026-12-09"]'));
    expect(today).toContain("2:00");
    expect(today).toContain("heute");
    const later = t(q(el, '[data-day="2026-12-10"]'));
    expect(later).toContain("–");
    expect(later).not.toContain("−7:00");
  });
  it("keeps one day and one session open", async () => {
    const { el } = await mount();
    await openSession(el, "2026-12-08", "s2");
    await press(el, "[data-session=s3]");
    expect(qa(el, "[data-editor]").map((n) => n.dataset.editor)).toEqual([
      "s3",
    ]);
    expect(q(el, "[data-session=s3]")!.getAttribute("aria-expanded")).toBe(
      "true",
    );
    await press(el, '[data-day="2026-12-07"]');
    expect(q(el, "[data-editor]")).toBeNull();
    expect(
      qa(el, '[data-day][aria-expanded="true"]').map((n) => n.dataset.day),
    ).toEqual(["2026-12-07"]);
  });
  it("says where credit from another day's call comes from", async () => {
    const { el } = await mount(
      weekWith({
        2: {
          carried: [{ date: "2026-12-08", start_time: "23:20", hours: 0.5 }],
        },
      }),
    );
    expect(t(q(el, "[data-carried]"))).toContain(
      "0:30 h vom Einsatz am Dienstag, 23:20 Uhr",
    );
  });
  it("is operated with real buttons", async () => {
    const { el } = await mount();
    for (const node of qa(el, "[data-day], [data-action]"))
      expect(node.tagName).toBe("BUTTON");
    for (const name of ["prev-week", "next-week", "menu"])
      expect(
        q(el, `[data-action=${name}]`)!.getAttribute("aria-label"),
      ).toBeTruthy();
  });
});
describe("week change", () => {
  it("offers a way back and closes what was open", async () => {
    const { el, hass } = await mount();
    expect(q(el, "[data-action=this-week]")).toBeNull();
    const before = weekWith(
      {},
      { week_start: "2026-11-30", week_end: "2026-12-06" },
    );
    before.days = [
      "2026-11-30",
      "2026-12-01",
      "2026-12-02",
      "2026-12-03",
      "2026-12-04",
      "2026-12-05",
      "2026-12-06",
    ].map((date, i) => ({ ...day(i), date }));
    hass.callWS.mockResolvedValueOnce(before);
    await press(el, "[data-action=prev-week]");
    expect(text(el)).toContain("30. November – 6. Dezember");
    expect(text(el)).not.toContain("Saldo bis gestern");
    expect(q(el, '[data-day][aria-expanded="true"]')).toBeNull();
    await press(el, "[data-action=this-week]");
    expect(hass.callWS).toHaveBeenLastCalledWith({ type: "arbeitszeit/week" });
    expect(
      q(el, '[data-day="2026-12-09"]')!.getAttribute("aria-expanded"),
    ).toBe("true");
  });
});
describe("breaks", () => {
  const settled = weekWith({
    0: {
      sessions: [
        session("a", {
          breaks: [brk("x", "deducted", "09:00", "09:30")],
        }),
      ],
    },
  });
  it("switches a settled break at once and keeps the typed text", async () => {
    const { el, hass } = await mount(settled);
    await openSession(el, "2026-12-07", "a");
    type(el, "note", "halb");
    expect(t(q(el, "[data-action=toggle-break]"))).toContain("Abgezogen");
    await press(el, "[data-action=toggle-break]");
    expect(hass.callWS).toHaveBeenCalledWith({
      type: "arbeitszeit/set_break",
      break_id: "x",
      deduct: false,
      shown: "deducted",
    });
    expect(input(el, "note").value).toBe("halb");
  });
  it.each([
    ["deduct-break", true],
    ["keep-break", false],
  ] as const)(
    "shows an open break as open and answers it with %s",
    async (action, deduct) => {
      const { el, hass } = await mount();
      await openSession(el, "2026-12-07", "s1");
      expect(t(q(el, "[data-session=s1]"))).toContain("1 Pause (offen)");
      expect(t(q(el, "[data-editor=s1]"))).toContain("offen");
      expect(q(el, "[data-action=toggle-break]")).toBeNull();
      await press(el, `[data-action=${action}]`);
      expect(hass.callWS).toHaveBeenCalledWith({
        type: "arbeitszeit/set_break",
        break_id: "b1",
        deduct,
        shown: "pending",
      });
    },
  );
  it("shows a refused switch in the editor", async () => {
    const { el, hass } = await mount(settled);
    await openSession(el, "2026-12-07", "a");
    hass.callWS.mockClear();
    hass.callWS.mockRejectedValueOnce(REFUSED);
    await press(el, "[data-action=toggle-break]");
    expect(t(q(el, "[data-editor] [data-error]"))).toContain("Abgelehnt");
    expect(hass.callWS).toHaveBeenLastCalledWith({ type: "arbeitszeit/week" });
  });
});
describe("an Einsatz", () => {
  it("offers both credit days when it crosses 22:00 and says when none is chosen", async () => {
    const { el, hass } = await mount(
      weekWith({ 1: { sessions: [call("c")] } }),
    );
    await openSession(el, "2026-12-08", "c");
    const editor = t(q(el, "[data-editor=c]"));
    expect(editor).toContain("Noch nicht angerechnet");
    expect(editor).toContain("Dienstag");
    expect(editor).toContain("Mittwoch");
    expect(input(el, "next-day-no").checked).toBe(false);
    expect(input(el, "next-day-yes").checked).toBe(false);
    check(el, "next-day-yes", true);
    await press(el, "[data-action=save]");
    expect(saves(hass)).toEqual([{ session_id: "c", credit_next_day: true }]);
  });
  it("names the day as text otherwise", async () => {
    const { el } = await mount(
      weekWith({
        1: {
          sessions: [
            call("c", {
              start_time: "23:00",
              end_time: "23:30",
              crosses_cutoff: false,
              credit_date: "2026-12-09",
            }),
          ],
        },
      }),
    );
    await openSession(el, "2026-12-08", "c");
    expect(t(q(el, "[data-editor=c]"))).toContain(
      "Zählt für Mittwoch, höchstens bis zum Soll.",
    );
    expect(q(el, "[data-field=next-day-yes]")).toBeNull();
  });
  it("saves the credit switch, the employer's hours and the times together", async () => {
    const { el, hass } = await mount(
      weekWith({
        1: { sessions: [call("c", { credit_date: "2026-12-08" })] },
      }),
    );
    await openSession(el, "2026-12-08", "c");
    type(el, "end", "22:45");
    check(el, "credit", false);
    type(el, "hours", "0:45");
    await press(el, "[data-action=save]");
    expect(saves(hass)).toEqual([
      {
        session_id: "c",
        end: "2026-12-08 22:45:00",
        no_credit: true,
        employer_credit_hours: "0:45",
      },
    ]);
    expect(calls(hass)).toEqual([]);
  });
  it("removes the employer's hours when the field is emptied", async () => {
    const { el, hass } = await mount(
      weekWith({
        1: { sessions: [call("c", { employer_minutes: 45 })] },
      }),
    );
    await openSession(el, "2026-12-08", "c");
    expect(input(el, "hours").value).toBe("0:45");
    type(el, "hours", "");
    await press(el, "[data-action=save]");
    expect(saves(hass)).toEqual([
      { session_id: "c", clear_employer_credit: true },
    ]);
  });
  it("can confirm an unconfirmed one", async () => {
    const { el, hass } = await mount(
      weekWith({ 1: { sessions: [call("c", { confirmed: false })] } }),
    );
    await press(el, '[data-day="2026-12-08"]');
    expect(t(q(el, "[data-session=c]"))).toContain("unbestätigt");
    await press(el, "[data-session=c]");
    await press(el, "[data-action=confirm-einsatz]");
    expect(hass.callWS).toHaveBeenCalledWith({
      type: "arbeitszeit/confirm_session",
      session_id: "c",
    });
  });
  it("says on the day that the credit day is missing", async () => {
    const { el } = await mount(weekWith({ 1: { sessions: [call("c")] } }));
    expect(t(q(el, '[data-day="2026-12-08"]'))).toContain(
      "Anrechnungstag fehlt",
    );
  });
});
describe("entering something for a day", () => {
  async function entry(kind: string, week: WeekData = weekWith({})) {
    const mounted = await mount(week);
    await press(mounted.el, "[data-action=add]");
    await press(mounted.el, `[data-action=add-${kind}]`);
    return mounted;
  }
  it("names the day on its button", async () => {
    const { el } = await mount();
    expect(t(q(el, "[data-action=add]"))).toContain("Für Mittwoch eintragen");
  });
  it.each(["work", "einsatz"])(
    "adds %s with the day filled in",
    async (kind) => {
      const { el, hass } = await entry(kind);
      type(el, "start", "8:00");
      type(el, "end", "930");
      await press(el, "[data-action=save]");
      expect(calls(hass)).toEqual([
        [
          "add_session",
          { date: "2026-12-09", start: "08:00", end: "09:30", kind },
        ],
      ]);
      expect(q(el, "[data-field=start]")).toBeNull();
    },
  );
  it("ends on the next day when the end lies before the start", async () => {
    const { el, hass } = await entry("einsatz");
    type(el, "start", "23:30");
    type(el, "end", "00:15");
    await settle(el);
    expect(text(el)).toContain("Ende am Folgetag");
    await press(el, "[data-action=save]");
    expect(calls(hass)).toEqual([
      [
        "add_session",
        {
          date: "2026-12-09",
          start: "23:30",
          end: "00:15",
          kind: "einsatz",
          end_date: "2026-12-10",
        },
      ],
    ]);
  });
  it.each([
    ["work", "add_session", { start: "08:00", end: "09:00" }],
    ["booking", "set_booking", { hours: "7:15" }],
    ["absence", "add_absence", {}],
  ])(
    "shows the refusal of the %s form and keeps it",
    async (kind, service, fill) => {
      const { el, hass } = await entry(kind);
      for (const [name, value] of Object.entries(fill))
        type(el, name, value as string);
      hass.callService.mockRejectedValueOnce(REFUSED);
      await press(el, "[data-action=save]");
      expect(calls(hass)[0][0]).toBe(service);
      expect(t(q(el, "[data-error]"))).toContain("Abgelehnt");
      expect(q(el, "[data-action=save]")).not.toBeNull();
    },
  );
  it("books an absence of the chosen kind up to a last day", async () => {
    const { el, hass } = await entry("absence");
    const kind = q(el, "[data-field=kind]") as HTMLSelectElement;
    expect([...kind.options].map((o) => o.value)).toEqual([
      "urlaub",
      "krank",
      "gleittag",
      "buerotag",
      "sonstiges",
    ]);
    kind.value = "krank";
    kind.dispatchEvent(new Event("change"));
    type(el, "until", "2026-12-11");
    check(el, "force", true);
    await press(el, "[data-action=save]");
    expect(calls(hass)).toEqual([
      [
        "add_absence",
        {
          start_date: "2026-12-09",
          end_date: "2026-12-11",
          kind: "krank",
          force: true,
        },
      ],
    ]);
  });
  it("removes an existing absence after a confirmation", async () => {
    const { el, hass } = await entry(
      "absence",
      weekWith({ 2: { absence: "urlaub" } }),
    );
    await press(el, "[data-action=remove]");
    expect(calls(hass)).toEqual([]);
    await press(el, "[data-action=confirm-remove]");
    expect(calls(hass)).toEqual([["delete_absence", { date: "2026-12-09" }]]);
  });
  it("changes booked hours without losing their note", async () => {
    const { el, hass } = await entry(
      "booking",
      weekWith({ 2: { booked_h: 6.5, booked_note: "Portal" } }),
    );
    expect(input(el, "hours").value).toBe("6:30");
    type(el, "hours", "7:00");
    await press(el, "[data-action=save]");
    expect(calls(hass)).toEqual([
      ["set_booking", { date: "2026-12-09", hours: "7:00", note: "Portal" }],
    ]);
  });
  it("removes booked hours after a confirmation", async () => {
    const { el, hass } = await entry(
      "booking",
      weekWith({ 2: { booked_h: 6.5 } }),
    );
    await press(el, "[data-action=remove]");
    await press(el, "[data-action=confirm-remove]");
    expect(calls(hass)).toEqual([["delete_booking", { date: "2026-12-09" }]]);
  });
  it("keeps what is being typed through a live update", async () => {
    const { el, hass } = await entry("work");
    type(el, "start", "08:0");
    hass.changed();
    await settle(el);
    expect(input(el, "start").value).toBe("08:0");
  });
});
describe("the balance correction", () => {
  it("sends hours, reason and day, and shows a refusal", async () => {
    const { el, hass } = await mount();
    await press(el, "[data-action=menu]");
    await press(el, "[data-action=adjust]");
    expect(calls(hass)).toEqual([]);
    type(el, "amount", "−1:30");
    type(el, "reason", "Ausgleich");
    hass.callService.mockRejectedValueOnce(REFUSED);
    await press(el, "[data-action=adjust]");
    expect(t(q(el, "[data-error]"))).toContain("Abgelehnt");
    await press(el, "[data-action=adjust]");
    expect(hass.callService).toHaveBeenLastCalledWith(
      "arbeitszeit",
      "adjust_balance",
      { hours: "-1:30", reason: "Ausgleich", date: "2026-12-09" },
    );
    expect(q(el, "[data-field=amount]")).toBeNull();
  });
});
describe("loading out of order", () => {
  it("ignores an answer that arrives after a newer one", async () => {
    const { el, hass } = await mount();
    let late: (week: WeekData) => void = () => {};
    hass.callWS.mockImplementationOnce(
      () => new Promise<WeekData>((resolve) => (late = resolve)),
    );
    hass.changed();
    await settle(el);
    hass.changed();
    await settle(el);
    late(weekWith({}, { week_start: "2026-11-30", week_end: "2026-12-06" }));
    await settle(el);
    expect(text(el)).toContain("7.–13. Dezember");
  });
});
describe("keyboard use", () => {
  const focused = (el: HTMLElement) =>
    el.shadowRoot!.activeElement as HTMLElement | null;
  const enter = async (el: Panel) => {
    (q(el, "form") as HTMLFormElement).requestSubmit();
    await settle(el);
  };
  it("saves with Enter and goes back to the session's row", async () => {
    const { el, hass } = await mount();
    await openSession(el, "2026-12-07", "s1");
    type(el, "note", "Plan");
    await enter(el);
    expect(saves(hass)).toEqual([{ session_id: "s1", note: "Plan" }]);
    expect(focused(el)?.dataset.session).toBe("s1");
  });
  it("goes back to the day when the session is gone", async () => {
    const { el, hass } = await mount();
    await openSession(el, "2026-12-07", "s1");
    await press(el, "[data-action=delete]");
    const gone = weekWith({});
    hass.callWS.mockResolvedValueOnce(gone);
    await press(el, "[data-action=confirm-delete]");
    expect(focused(el)?.dataset.day).toBe("2026-12-07");
  });
  it("goes back to the day when a push overtakes the deleting reload", async () => {
    const { el, hass } = await mount();
    await openSession(el, "2026-12-07", "s1");
    await press(el, "[data-action=delete]");
    const held: (() => void)[] = [];
    hass.callWS.mockImplementation(
      () => new Promise((resolve) => held.push(() => resolve(weekWith({})))),
    );
    await press(el, "[data-action=confirm-delete]");
    hass.changed();
    await settle(el);
    held[0]();
    await settle(el);
    held[1]();
    await settle(el);
    expect(focused(el)?.dataset.day).toBe("2026-12-07");
  });
  it("goes back to the day at once while the reload after deleting is pending", async () => {
    const { el, hass } = await mount();
    await openSession(el, "2026-12-07", "s1");
    await press(el, "[data-action=delete]");
    hass.callWS.mockImplementation(() => new Promise(() => {}));
    click(el, "[data-action=confirm-delete]");
    await settle(el);
    expect(focused(el)?.dataset.day).toBe("2026-12-07");
  });
  it.each(["save", "cancel"])(
    "returns to the add button after %s",
    async (action) => {
      const { el } = await mount(weekWith({}));
      await press(el, "[data-action=add]");
      await press(el, "[data-action=add-booking]");
      type(el, "hours", "7:00");
      await press(el, `[data-action=${action}]`);
      expect(focused(el)?.dataset.action).toBe("add");
    },
  );
});
describe("the day of a time", () => {
  const night = () =>
    weekWith({
      0: {
        sessions: [
          session("n", {
            start_time: "23:50",
            end_date: "2026-12-08",
            end_time: "00:30",
          }),
        ],
      },
    });
  const select = (el: Panel, name: string) =>
    q(el, `[data-field=${name}]`) as HTMLSelectElement;
  async function choose(el: Panel, name: string, value: string) {
    select(el, name).value = value;
    select(el, name).dispatchEvent(new Event("change", { bubbles: true }));
    await settle(el);
  }
  it("is offered for a night and lets the start move past midnight", async () => {
    const { el, hass } = await mount(night());
    await openSession(el, "2026-12-07", "n");
    expect(select(el, "start-day").value).toBe("0");
    expect(select(el, "end-day").value).toBe("1");
    expect([...select(el, "end-day").options].map((o) => t(o).trim())).toEqual([
      "Montag",
      "Dienstag",
    ]);
    type(el, "start", "00:10");
    await choose(el, "start-day", "1");
    await press(el, "[data-action=save]");
    expect(saves(hass)).toEqual([
      { session_id: "n", start: "2026-12-08 00:10:00" },
    ]);
  });
  it("is preselected when a typed end lies before the start", async () => {
    const { el, hass } = await mount();
    await openSession(el, "2026-12-07", "s1");
    expect(q(el, "[data-field=end-day]")).toBeNull();
    type(el, "end", "00:30");
    await settle(el);
    expect(select(el, "end-day").value).toBe("1");
    await press(el, "[data-action=save]");
    expect(saves(hass)).toEqual([
      { session_id: "s1", end: "2026-12-08 00:30:00" },
    ]);
  });
  it("is offered for a session still running from the day before", async () => {
    const running = session("r", {
      date: "2026-12-08",
      start_time: "22:00",
      end_date: null,
      end_time: null,
      running: true,
    });
    const { el } = await mount(weekWith({ 1: { sessions: [running] } }));
    await openSession(el, "2026-12-08", "r");
    expect(select(el, "end-day")).not.toBeNull();
  });
});
describe("a running detected Einsatz", () => {
  it("ends with its alarm instead of offering an end", async () => {
    const running = call("c", {
      end_date: null,
      end_time: null,
      running: true,
      ends_with_alarm: true,
      crosses_cutoff: false,
      credit_date: "2026-12-08",
    });
    const { el, hass } = await mount(weekWith({ 1: { sessions: [running] } }));
    await openSession(el, "2026-12-08", "c");
    expect(q(el, "[data-field=end]")).toBeNull();
    expect(t(q(el, "[data-editor=c]"))).toContain("Endet mit dem Alarm");
    type(el, "note", "Alarm");
    await press(el, "[data-action=save]");
    expect(saves(hass)).toEqual([{ session_id: "c", note: "Alarm" }]);
  });
});
describe("with crediting switched off", () => {
  it("says nothing about a credit day", async () => {
    const week = weekWith(
      {
        1: {
          sessions: [
            call("c"),
            call("d", { crosses_cutoff: false, credit_date: "2026-12-08" }),
          ],
        },
      },
      { crediting: false },
    );
    const { el } = await mount(week);
    expect(t(q(el, '[data-day="2026-12-08"]'))).not.toContain(
      "Anrechnungstag fehlt",
    );
    await openSession(el, "2026-12-08", "c");
    expect(q(el, "[data-field=next-day-yes]")).toBeNull();
    expect(t(q(el, "[data-editor=c]"))).not.toContain("Noch nicht angerechnet");
    await press(el, "[data-session=d]");
    expect(t(q(el, "[data-editor=d]"))).not.toContain("Zählt für");
  });
});
describe("not losing input", () => {
  it("says so when the open session was deleted elsewhere", async () => {
    const { el, hass } = await mount();
    await openSession(el, "2026-12-07", "s1");
    type(el, "note", "halb");
    hass.callWS.mockResolvedValueOnce(weekWith({}));
    hass.changed();
    await settle(el);
    expect(q(el, "[data-editor]")).toBeNull();
    expect(t(q(el, "[data-gone]"))).toContain("gelöscht oder verschoben");
  });
  it("stays on the shown week while something is typed", async () => {
    const { el, hass } = await mount();
    await openSession(el, "2026-12-07", "s1");
    hass.changed();
    await settle(el);
    expect(hass.callWS).toHaveBeenLastCalledWith({ type: "arbeitszeit/week" });
    type(el, "note", "halb");
    hass.changed();
    await settle(el);
    expect(hass.callWS).toHaveBeenLastCalledWith({
      type: "arbeitszeit/week",
      week_start: "2026-12-07",
    });
    await press(el, "[data-action=next-week]");
    expect(hass.callWS).toHaveBeenLastCalledWith({
      type: "arbeitszeit/week",
      week_start: "2026-12-14",
    });
  });
});
describe("focus", () => {
  const focused = (el: HTMLElement) =>
    (el.shadowRoot!.activeElement as HTMLElement | null)?.dataset.action;
  it("moves between delete and its confirmation", async () => {
    const { el } = await mount();
    await openSession(el, "2026-12-07", "s1");
    await press(el, "[data-action=delete]");
    expect(focused(el)).toBe("cancel-delete");
    await press(el, "[data-action=cancel-delete]");
    expect(focused(el)).toBe("delete");
  });
  it("moves between remove and its confirmation", async () => {
    const { el } = await mount(weekWith({ 2: { booked_h: 6 } }));
    await press(el, "[data-action=add]");
    await press(el, "[data-action=add-booking]");
    await press(el, "[data-action=remove]");
    expect(focused(el)).toBe("cancel-remove");
    await press(el, "[data-action=cancel-remove]");
    expect(focused(el)).toBe("remove");
  });
  it("returns to the menu button after a correction", async () => {
    const { el } = await mount();
    await press(el, "[data-action=menu]");
    type(el, "amount", "1:00");
    type(el, "reason", "Ausgleich");
    await press(el, "[data-action=adjust]");
    expect(focused(el)).toBe("menu");
  });
});
describe("a balance correction without a date", () => {
  it("asks for one before sending", async () => {
    const { el, hass } = await mount();
    await press(el, "[data-action=menu]");
    type(el, "amount", "1:00");
    type(el, "reason", "Ausgleich");
    type(el, "date", "");
    await press(el, "[data-action=adjust]");
    expect(t(q(el, "[data-error]"))).toContain("Datum");
    expect(calls(hass)).toEqual([]);
  });
});

describe("an Einsatz being retimed", () => {
  const chosen = () =>
    weekWith({
      1: { sessions: [call("c", { credit_date: "2026-12-08" })] },
    });
  it("asks for the credit day after saving and sends none", async () => {
    const { el, hass } = await mount(chosen());
    await openSession(el, "2026-12-08", "c");
    check(el, "next-day-yes", true);
    type(el, "end", "22:45");
    await settle(el);
    expect(t(q(el, "[data-editor=c]"))).toContain(
      "Anrechnungstag nach dem Speichern wählen",
    );
    expect(q(el, "[data-field=next-day-yes]")).toBeNull();
    await press(el, "[data-action=save]");
    expect(saves(hass)).toEqual([
      { session_id: "c", end: "2026-12-08 22:45:00" },
    ]);
  });
  it("names no day for hours that are about to change", async () => {
    const short = call("c", {
      crosses_cutoff: false,
      credit_date: "2026-12-08",
    });
    const { el } = await mount(weekWith({ 1: { sessions: [short] } }));
    await openSession(el, "2026-12-08", "c");
    type(el, "end", "21:45");
    await settle(el);
    expect(t(q(el, "[data-editor=c]"))).not.toContain("Zählt für");
  });
  it("counts the employer's hours in full", async () => {
    const short = call("c", {
      crosses_cutoff: false,
      credit_date: "2026-12-08",
    });
    const { el } = await mount(weekWith({ 1: { sessions: [short] } }));
    await openSession(el, "2026-12-08", "c");
    type(el, "hours", "0:45");
    await settle(el);
    expect(t(q(el, "[data-editor=c]"))).toContain("Zählt für Dienstag.");
    expect(t(q(el, "[data-editor=c]"))).not.toContain("höchstens");
  });
});
describe("the resulting duration", () => {
  const duration = (el: Panel) => t(q(el, "[data-duration]"));
  it("appears once a time is changed", async () => {
    const { el } = await mount();
    await openSession(el, "2026-12-07", "s1");
    expect(q(el, "[data-duration]")).toBeNull();
    type(el, "end", "12:20");
    await settle(el);
    expect(duration(el)).toContain("Dauer 4:20 h");
  });
  it("shows a wrong day before saving", async () => {
    const { el } = await mount();
    await openSession(el, "2026-12-07", "s1");
    type(el, "end", "07:50");
    await settle(el);
    expect(duration(el)).toContain("Dauer 23:50 h");
  });
  it("is shown for a session over midnight", async () => {
    const night = session("n", {
      start_time: "23:50",
      end_date: "2026-12-08",
      end_time: "00:30",
    });
    const { el } = await mount(weekWith({ 0: { sessions: [night] } }));
    await openSession(el, "2026-12-07", "n");
    expect(duration(el)).toContain("Dauer 0:40 h");
  });
  it("is shown for a new entry", async () => {
    const { el } = await mount(weekWith({}));
    await press(el, '[data-day="2026-12-09"]');
    await press(el, '[data-day="2026-12-09"]');
    await press(el, "[data-action=add]");
    await press(el, "[data-action=add-work]");
    type(el, "start", "23:00");
    type(el, "end", "00:15");
    await settle(el);
    expect(duration(el)).toContain("Dauer 1:15 h");
  });
});
describe("a refused delete", () => {
  it("returns to the delete button", async () => {
    const { el, hass } = await mount();
    await openSession(el, "2026-12-07", "s1");
    hass.callService.mockRejectedValueOnce(REFUSED);
    await press(el, "[data-action=delete]");
    await press(el, "[data-action=confirm-delete]");
    const active = el.shadowRoot!.activeElement as HTMLElement | null;
    expect(active?.dataset.action).toBe("delete");
  });
});
describe("a reload that crosses midnight while typing starts", () => {
  it("keeps the shown week and asks for it again", async () => {
    const { el, hass } = await mount();
    await openSession(el, "2026-12-07", "s1");
    let answer!: (week: WeekData) => void;
    hass.callWS.mockImplementationOnce(
      () => new Promise<WeekData>((resolve) => (answer = resolve)),
    );
    hass.changed();
    type(el, "note", "halb");
    hass.callWS.mockClear();
    answer({ ...weekWith({}), week_start: "2026-12-14" });
    await settle(el);
    expect(input(el, "note").value).toBe("halb");
    expect(hass.callWS.mock.calls).toEqual([
      [{ type: "arbeitszeit/week", week_start: "2026-12-07" }],
    ]);
    hass.changed();
    await settle(el);
    expect(hass.callWS).toHaveBeenLastCalledWith({
      type: "arbeitszeit/week",
      week_start: "2026-12-07",
    });
  });
});

describe("typing in the week still shown after a week change", () => {
  const TARGET = "2026-12-14";
  const next = () => ({ ...weekWith({}), week_start: TARGET });
  let asked: (string | undefined)[];
  let held: (() => void)[];
  async function changing(outcome: "fails" | "is slow") {
    const mounted = await mount();
    asked = [];
    held = [];
    mounted.hass.callWS.mockImplementation((msg: unknown) => {
      const { week_start: start } = msg as { week_start?: string };
      asked.push(start);
      if (asked.length > 20) return new Promise(() => {});
      if (start !== TARGET) return Promise.resolve(WEEK);
      if (outcome === "fails") return Promise.reject(REFUSED);
      return new Promise((resolve) => held.push(() => resolve(next())));
    });
    await press(mounted.el, "[data-action=next-week]");
    await openSession(mounted.el, "2026-12-07", "s1");
    type(mounted.el, "note", "halb");
    asked = [];
    return mounted;
  }
  it.each(["fails", "is slow"] as const)(
    "asks once for the shown week when the change %s",
    async (outcome) => {
      const { el, hass } = await changing(outcome);
      held.forEach((answer) => answer());
      await settle(el);
      hass.changed();
      await settle(el);
      expect(asked).toEqual(["2026-12-07"]);
      expect(input(el, "note").value).toBe("halb");
    },
  );
  it.each(["fails", "is slow"] as const)(
    "stays after cancelling when the change %s",
    async (outcome) => {
      const { el, hass } = await changing(outcome);
      await press(el, "[data-action=cancel]");
      held.forEach((answer) => answer());
      await settle(el);
      hass.changed();
      await settle(el);
      expect(asked).not.toContain(TARGET);
      expect(q(el, '[data-day="2026-12-07"]')).not.toBeNull();
    },
  );
});
describe("an unanswered alarm", () => {
  const waiting = () =>
    call("c", {
      start_time: "10:00",
      end_date: null,
      end_time: null,
      running: true,
      ends_with_alarm: true,
      alarm_unanswered: true,
      crosses_cutoff: false,
      credit_date: "2026-12-08",
    });
  it("offers the normal end field and no word about the phone", async () => {
    const { el } = await mount(weekWith({ 1: { sessions: [waiting()] } }));
    await openSession(el, "2026-12-08", "c");
    const editor = t(q(el, "[data-editor=c]"));
    expect(q(el, "[data-field=end]")).not.toBeNull();
    expect(editor).not.toContain("Endet mit dem Alarm");
    expect(editor).not.toContain("Handy");
  });
  it("saves the entered end", async () => {
    const { el, hass } = await mount(
      weekWith({ 1: { sessions: [waiting()] } }),
    );
    await openSession(el, "2026-12-08", "c");
    type(el, "end", "10:20");
    await press(el, "[data-action=save]");
    expect(saves(hass)).toEqual([
      { session_id: "c", end: "2026-12-08 10:20:00" },
    ]);
  });
  it("still saves a note without an end", async () => {
    const { el, hass } = await mount(
      weekWith({ 1: { sessions: [waiting()] } }),
    );
    await openSession(el, "2026-12-08", "c");
    type(el, "note", "Übung");
    await press(el, "[data-action=save]");
    expect(saves(hass)).toEqual([{ session_id: "c", note: "Übung" }]);
  });
});
describe("the selected week", () => {
  const weekOf = (start: string): WeekData => {
    const dates = [0, 1, 2, 3, 4, 5, 6].map((i) =>
      new Date(Date.parse(start) + i * 86400000).toISOString().slice(0, 10),
    );
    return {
      ...weekWith({}),
      week_start: start,
      week_end: dates[6],
      days: dates.map((date, i) => ({ ...day(i), date })),
    };
  };
  type Pending = {
    start?: string;
    offset?: number;
    answer(): void;
    fail(): void;
  };
  let pending: Pending[];
  async function held() {
    const mounted = await mount();
    pending = [];
    mounted.hass.callWS.mockImplementation((msg: unknown) => {
      const { week_start: start, week_offset: offset } = msg as {
        week_start?: string;
        week_offset?: number;
      };
      return new Promise((resolve, reject) =>
        pending.push({
          start,
          offset,
          answer: () => resolve(start ? weekOf(start) : WEEK),
          fail: () => reject(REFUSED),
        }),
      );
    });
    return mounted;
  }
  const shown = (el: Panel) => (q(el, "[data-day]") as HTMLElement).dataset.day;
  const asked = () => pending.map((p) => p.start);
  async function reply(el: Panel, how: "answer" | "fail", index: number) {
    pending[index][how]();
    await settle(el);
  }
  async function tap(el: Panel, action: string) {
    await press(el, `[data-action=${action}]`);
  }
  it("changes only when the answer arrives", async () => {
    const { el } = await held();
    await tap(el, "next-week");
    expect(shown(el)).toBe("2026-12-07");
    await reply(el, "answer", 0);
    expect(shown(el)).toBe("2026-12-14");
  });
  it("counts every quick tap", async () => {
    const { el } = await held();
    await tap(el, "next-week");
    await tap(el, "next-week");
    expect(asked()).toEqual(["2026-12-14", "2026-12-21"]);
    await reply(el, "answer", 0);
    expect(shown(el)).toBe("2026-12-07");
    await reply(el, "answer", 1);
    expect(shown(el)).toBe("2026-12-21");
  });
  it("follows two quick taps after a failed change", async () => {
    const { el } = await held();
    await tap(el, "next-week");
    await reply(el, "fail", 0);
    await tap(el, "next-week");
    await tap(el, "next-week");
    await reply(el, "answer", 1);
    await reply(el, "answer", 2);
    expect(shown(el)).toBe("2026-12-21");
    expect(q(el, "[data-error]")).toBeNull();
  });
  it("stays when a reload overtakes a slow change and both fail", async () => {
    const { el, hass } = await held();
    await tap(el, "next-week");
    hass.changed();
    await settle(el);
    await reply(el, "fail", 0);
    await reply(el, "fail", 1);
    hass.changed();
    await settle(el);
    expect(asked()).toEqual(["2026-12-14", "2026-12-14", undefined]);
    expect(shown(el)).toBe("2026-12-07");
  });
  it("is reached by the reload that overtakes a slow change", async () => {
    const { el, hass } = await held();
    await tap(el, "next-week");
    hass.changed();
    await settle(el);
    await reply(el, "answer", 1);
    await reply(el, "fail", 0);
    expect(shown(el)).toBe("2026-12-14");
    expect(q(el, "[data-error]")).toBeNull();
  });
  it("goes back with Heute, also from a pending week", async () => {
    const { el } = await held();
    await tap(el, "prev-week");
    await reply(el, "answer", 0);
    await tap(el, "this-week");
    await tap(el, "next-week");
    expect(asked()).toEqual(["2026-11-30", undefined, undefined]);
    expect(pending[2].offset).toBe(1);
    await reply(el, "fail", 2);
    expect(shown(el)).toBe("2026-11-30");
  });
  it("leaves what was typed before the tap", async () => {
    const { el } = await held();
    await openSession(el, "2026-12-07", "s1");
    type(el, "note", "halb");
    await tap(el, "next-week");
    expect(asked()).toEqual(["2026-12-14"]);
    await reply(el, "answer", 0);
    expect(shown(el)).toBe("2026-12-14");
  });
  it.each(["save", "cancel"])(
    "does not jump to a failed week after %s",
    async (action) => {
      const { el } = await held();
      await tap(el, "next-week");
      await openSession(el, "2026-12-07", "s1");
      type(el, "note", "halb");
      await reply(el, "fail", 0);
      await tap(el, action);
      if (action === "save") await reply(el, "answer", 1);
      expect(asked().slice(1)).not.toContain("2026-12-14");
    },
  );
  it("counts from the real week after Heute, also after midnight", async () => {
    const { el } = await held();
    await tap(el, "prev-week");
    await reply(el, "answer", 0);
    await tap(el, "this-week");
    await tap(el, "prev-week");
    await tap(el, "next-week");
    await tap(el, "next-week");
    expect(pending.slice(1).map((p) => [p.start, p.offset])).toEqual([
      [undefined, undefined],
      [undefined, -1],
      [undefined, undefined],
      [undefined, 1],
    ]);
  });
  it.each(["save", "cancel"])(
    "drops a pending change once something is typed, also after %s",
    async (action) => {
      const { el } = await held();
      await tap(el, "next-week");
      await openSession(el, "2026-12-07", "s1");
      type(el, "note", "halb");
      await tap(el, action);
      await reply(el, "answer", 0);
      expect(shown(el)).toBe("2026-12-07");
    },
  );
  it.each(["save", "cancel"])(
    "drops a pending change for a new entry, also after %s",
    async (action) => {
      const { el } = await held();
      await tap(el, "next-week");
      await press(el, '[data-day="2026-12-07"]');
      await press(el, "[data-action=add]");
      await press(el, "[data-action=add-work]");
      type(el, "start", "08:00");
      type(el, "end", "09:00");
      await tap(el, action);
      await reply(el, "answer", 0);
      expect(shown(el)).toBe("2026-12-07");
    },
  );
  it("loads the shown week at once when typing drops a change", async () => {
    const { el } = await held();
    await tap(el, "next-week");
    await openSession(el, "2026-12-07", "s1");
    type(el, "note", "halb");
    type(el, "note", "halb so");
    await settle(el);
    expect(asked()).toEqual(["2026-12-14", "2026-12-07"]);
  });
  async function correcting() {
    const mounted = await held();
    await tap(mounted.el, "menu");
    return mounted;
  }
  it("drops a change once a correction is typed", async () => {
    const { el } = await correcting();
    await tap(el, "next-week");
    type(el, "amount", "1:00");
    await settle(el);
    await reply(el, "answer", 0);
    expect(shown(el)).toBe("2026-12-07");
  });
  it("keeps a typed correction's week when a late reload crosses over", async () => {
    const { el, hass } = await correcting();
    type(el, "reason", "Ausgleich");
    hass.changed();
    await settle(el);
    expect(asked()).toEqual(["2026-12-07"]);
  });
  it("still follows a tap made after typing a correction", async () => {
    const { el } = await correcting();
    type(el, "amount", "1:00");
    await tap(el, "next-week");
    expect(asked()).toEqual(["2026-12-14"]);
    await reply(el, "answer", 0);
    expect(shown(el)).toBe("2026-12-14");
  });
  it.each(["export-period", "export-from"])(
    "keeps the change while %s is used",
    async (field) => {
      const { el } = await correcting();
      const set = (name: string, value: string) => {
        const control = input(el, name);
        control.value = value;
        for (const kind of ["input", "change"])
          control.dispatchEvent(new Event(kind, { bubbles: true }));
      };
      set("export-period", "custom");
      await settle(el);
      await tap(el, "next-week");
      set(field, field === "export-period" ? "custom" : "2026-12-01");
      await settle(el);
      expect(asked()).toEqual(["2026-12-14"]);
      await reply(el, "answer", 0);
      expect(shown(el)).toBe("2026-12-14");
    },
  );
});

describe("the end of an Einsatz open for days", () => {
  it("offers every day up to today", async () => {
    const open = call("c", {
      date: "2026-12-07",
      end_date: null,
      end_time: null,
      running: true,
    });
    const { el } = await mount(weekWith({ 0: { sessions: [open] } }));
    await openSession(el, "2026-12-07", "c");
    const options = [
      ...(q(el, "[data-field=end-day]") as HTMLSelectElement).options,
    ].map((o) => t(o).trim());
    expect(options).toEqual(["Montag", "Dienstag", "Mittwoch"]);
  });
  it("sends the chosen later day as the end", async () => {
    const open = call("c", {
      date: "2026-12-07",
      end_date: null,
      end_time: null,
      running: true,
    });
    const { el, hass } = await mount(weekWith({ 0: { sessions: [open] } }));
    await openSession(el, "2026-12-07", "c");
    type(el, "end", "22:00");
    const select = q(el, "[data-field=end-day]") as HTMLSelectElement;
    select.value = "2";
    select.dispatchEvent(new Event("change", { bubbles: true }));
    await settle(el);
    await press(el, "[data-action=save]");
    expect(saves(hass)[0]).toMatchObject({ end: "2026-12-09 22:00:00" });
  });
});
describe("saving over a value changed meanwhile", () => {
  const CONFLICT = (field: string, stored: unknown) => ({
    conflicts: [{ field, stored }],
  });
  async function editing(over: Record<string, unknown> = {}) {
    const hass = fakeHass({ "arbeitszeit/week": WEEK });
    const el = document.createElement("arbeitszeit-panel") as Panel;
    el.hass = hass;
    document.body.appendChild(el);
    await settle(el);
    await openSession(el, "2026-12-07", "s1");
    return { el, hass, over };
  }
  it("sends the value shown when editing began for each changed field only", async () => {
    const { el, hass } = await editing();
    type(el, "end", "11:50");
    type(el, "note", "Plan");
    await press(el, "[data-action=save]");
    expect(shownOf(hass)).toEqual([{ end: "2026-12-07 12:00:00", note: "" }]);
  });
  it("names both values and saves nothing more when the stored one differs", async () => {
    const { el, hass } = await editing();
    hass.callWS.mockImplementationOnce(async () =>
      CONFLICT("end", "2026-12-07 15:00:00"),
    );
    type(el, "end", "14:50");
    await press(el, "[data-action=save]");
    expect(text(el)).toContain("Das Ende wurde inzwischen auf 15:00 geändert.");
    expect(t(q(el, "[data-action=keep-mine]"))).toContain(
      "Meinen Wert speichern (14:50)",
    );
    expect(t(q(el, "[data-action=take-stored]"))).toContain("15:00 übernehmen");
    expect(q(el, "[data-field=end]")).not.toBeNull();
    expect(saves(hass)).toHaveLength(1);
  });
  it("saves my value against the stored one after choosing it", async () => {
    const { el, hass } = await editing();
    hass.callWS.mockImplementationOnce(async () =>
      CONFLICT("end", "2026-12-07 15:00:00"),
    );
    type(el, "end", "14:50");
    await press(el, "[data-action=save]");
    await press(el, "[data-action=keep-mine]");
    expect(saves(hass)).toEqual([
      { session_id: "s1", end: "2026-12-07 14:50:00" },
      { session_id: "s1", end: "2026-12-07 14:50:00" },
    ]);
    expect(shownOf(hass)[1]).toEqual({ end: "2026-12-07 15:00:00" });
    expect(q(el, "[data-action=keep-mine]")).toBeNull();
  });
  it("drops my value and reloads after taking the stored one", async () => {
    const { el, hass } = await editing();
    hass.callWS.mockImplementationOnce(async () =>
      CONFLICT("end", "2026-12-07 15:00:00"),
    );
    type(el, "end", "14:50");
    await press(el, "[data-action=save]");
    const before = hass.callWS.mock.calls.length;
    await press(el, "[data-action=take-stored]");
    expect(saves(hass)).toHaveLength(1);
    expect(hass.callWS.mock.calls.length).toBeGreaterThan(before);
    expect(q(el, "[data-action=take-stored]")).toBeNull();
    expect(input(el, "end").value).toBe("12:00");
  });
  it("keeps my other changes when one field is taken from the store", async () => {
    const { el, hass } = await editing();
    hass.callWS.mockImplementationOnce(async () =>
      CONFLICT("end", "2026-12-07 15:00:00"),
    );
    type(el, "end", "14:50");
    type(el, "note", "Plan");
    await press(el, "[data-action=save]");
    await press(el, "[data-action=take-stored]");
    expect(input(el, "note").value).toBe("Plan");
    await press(el, "[data-action=save]");
    expect(saves(hass)[1]).toEqual({ session_id: "s1", note: "Plan" });
  });
  it.each([
    [
      "start",
      "2026-12-07 07:30:00",
      "Der Beginn wurde inzwischen auf 07:30 geändert.",
    ],
    ["note", "Neu", "Die Notiz wurde inzwischen auf „Neu“ geändert."],
  ])("words a changed %s", async (field, stored, sentence) => {
    const { el, hass } = await editing();
    hass.callWS.mockImplementationOnce(async () => CONFLICT(field, stored));
    type(el, field, field === "start" ? "08:15" : "Mein");
    await press(el, "[data-action=save]");
    expect(text(el)).toContain(sentence);
  });
  it("keeps the first shown value when the week reloaded meanwhile", async () => {
    const { el, hass } = await editing();
    type(el, "end", "11:50");
    const moved = structuredClone(WEEK);
    moved.days[0].sessions[0].end_time = "15:00";
    hass.callWS.mockImplementation(async (msg: Record<string, unknown>) =>
      msg.type === "arbeitszeit/week" ? structuredClone(moved) : {},
    );
    hass.changed();
    await settle(el);
    await press(el, "[data-action=save]");
    expect(shownOf(hass)).toEqual([{ end: "2026-12-07 12:00:00" }]);
  });
  it("shows the refusal when the session was deleted meanwhile", async () => {
    const { el, hass } = await editing();
    hass.callWS.mockRejectedValueOnce({
      code: "service_validation_error",
      message: "Validation error: This session does not exist",
    });
    type(el, "note", "Plan");
    await press(el, "[data-action=save]");
    expect(t(q(el, "[data-error]"))).toContain("This session does not exist");
  });
  const TWO = {
    conflicts: [
      { field: "end", stored: "2026-12-07 15:00:00" },
      { field: "note", stored: "Neu" },
    ],
  };
  const choose = (el: Panel, field: string, action: string) =>
    press(el, `[data-conflict=${field}] [data-action=${action}]`);
  const focused = (el: HTMLElement) =>
    el.shadowRoot!.activeElement as HTMLElement | null;
  async function twoClashes() {
    const ctx = await editing();
    ctx.hass.callWS.mockImplementationOnce(async () => structuredClone(TWO));
    type(ctx.el, "end", "14:50");
    type(ctx.el, "note", "Mein");
    await press(ctx.el, "[data-action=save]");
    return ctx;
  }
  it.each([
    [["keep-mine", "keep-mine"], { end: "2026-12-07 14:50:00", note: "Mein" }],
    [["keep-mine", "take-stored"], { end: "2026-12-07 14:50:00" }],
    [["take-stored", "keep-mine"], { note: "Mein" }],
  ] as const)(
    "saves the right values for the choices %j on two conflicts",
    async (choices, expected) => {
      const { el, hass } = await twoClashes();
      await choose(el, "end", choices[0]);
      await choose(el, "note", choices[1]);
      expect(saves(hass)).toEqual([
        { session_id: "s1", end: "2026-12-07 14:50:00", note: "Mein" },
        { session_id: "s1", ...expected },
      ]);
    },
  );
  it.each([
    ["end", "note"],
    ["note", "end"],
  ])(
    "saves both against the stored values choosing %s then %s",
    async (a, b) => {
      const { el, hass } = await twoClashes();
      await choose(el, a, "keep-mine");
      await choose(el, b, "keep-mine");
      expect(shownOf(hass)[1]).toEqual({
        end: "2026-12-07 15:00:00",
        note: "Neu",
      });
    },
  );
  it("saves nothing when both stored values are taken", async () => {
    const { el, hass } = await twoClashes();
    await choose(el, "end", "take-stored");
    await choose(el, "note", "take-stored");
    expect(saves(hass)).toHaveLength(1);
  });
  it("puts focus on the save button after taking the stored value", async () => {
    const { el } = await editing();
    const { hass } = { hass: (el as unknown as { hass: FakeHass }).hass };
    hass.callWS.mockImplementationOnce(async () => ({
      conflicts: [{ field: "end", stored: "2026-12-07 15:00:00" }],
    }));
    type(el, "end", "14:50");
    await press(el, "[data-action=save]");
    await press(el, "[data-action=take-stored]");
    expect(focused(el)?.dataset.action).toBe("save");
  });
  it("puts focus on the next conflict, not on its twin button", async () => {
    const { el } = await twoClashes();
    await choose(el, "end", "keep-mine");
    expect(focused(el)?.dataset.conflict).toBe("note");
  });
  it("names the value that will be saved when the field changes again", async () => {
    const { el, hass } = await editing();
    hass.callWS.mockImplementationOnce(async () => ({
      conflicts: [{ field: "end", stored: "2026-12-07 15:00:00" }],
    }));
    type(el, "end", "14:50");
    await press(el, "[data-action=save]");
    type(el, "end", "14:55");
    await settle(el);
    expect(t(q(el, "[data-action=keep-mine]"))).toContain("(14:55)");
    await press(el, "[data-action=keep-mine]");
    expect(saves(hass)[1]).toEqual({
      session_id: "s1",
      end: "2026-12-07 14:55:00",
    });
  });
});
describe("the button of a cleared employer value", () => {
  it("names the empty value it will save", async () => {
    const einsatz = call("e", {
      date: "2026-12-08",
      start_time: "19:00",
      end_time: "19:45",
      crosses_cutoff: false,
      credit_date: "2026-12-08",
      employer_minutes: 45,
    });
    const { el, hass } = await mount(weekWith({ 1: { sessions: [einsatz] } }));
    await openSession(el, "2026-12-08", "e");
    hass.callWS.mockImplementationOnce(async () => ({
      conflicts: [{ field: "employer_minutes", stored: 60 }],
    }));
    type(el, "hours", "0:30");
    await press(el, "[data-action=save]");
    type(el, "hours", "");
    await settle(el);
    expect(t(q(el, "[data-action=keep-mine]"))).toContain("(leer)");
  });
});
describe("focus when the open session disappears", () => {
  it("leaves focus alone while typing elsewhere", async () => {
    const { el, hass } = await mount();
    await openSession(el, "2026-12-07", "s1");
    const other = q(el, '[data-day="2026-12-08"]')!;
    other.focus();
    hass.callWS.mockImplementation(async () => structuredClone(weekWith({})));
    hass.changed();
    await settle(el);
    expect(el.shadowRoot!.activeElement).toBe(other);
  });
  it("goes to the day when the edited session was deleted elsewhere", async () => {
    const { el, hass } = await mount();
    await openSession(el, "2026-12-07", "s1");
    input(el, "note").focus();
    hass.callWS.mockImplementation(async () => structuredClone(weekWith({})));
    hass.changed();
    await settle(el);
    expect(
      (el.shadowRoot!.activeElement as HTMLElement | null)?.dataset.day,
    ).toBe("2026-12-07");
  });
});
