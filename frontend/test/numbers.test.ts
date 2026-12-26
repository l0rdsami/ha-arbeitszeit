import { beforeEach, describe, expect, it } from "vitest";
import "../src/main";
import type { Hass, WeekData } from "../src/types";
import {
  WEEK,
  click,
  day,
  fakeHass,
  input,
  press,
  q,
  qa,
  session,
  settle,
  t,
  type,
  type FakeHass,
} from "./fixtures";

type Panel = HTMLElement & { hass: Hass; updateComplete: Promise<boolean> };
const week = (
  days: Record<number, Record<string, unknown>> = {},
  over: Partial<WeekData> = {},
): WeekData => ({
  ...WEEK,
  days: [0, 1, 2, 3, 4, 5, 6].map((i) => day(i, days[i])),
  pending_breaks: [],
  ...over,
});
async function mount(data: WeekData = week(), answers = {}) {
  const hass = fakeHass({ "arbeitszeit/week": data, ...answers });
  const el = document.createElement("arbeitszeit-panel") as Panel;
  el.hass = hass;
  document.body.appendChild(el);
  await settle(el);
  return { el, hass };
}
const calls = (hass: FakeHass) =>
  hass.callService.mock.calls.map((c) => [c[1], c[2]]);
async function open(el: Panel, date = "2026-12-09") {
  const row = q(el, `[data-day="${date}"]`)!;
  if (row.getAttribute("aria-expanded") !== "true")
    await press(el, `[data-day="${date}"]`);
}
const raw = (node: Element | null) => node!.textContent!;
beforeEach(() => {
  document.body.innerHTML = "";
});

describe("Einsätze that need a decision", () => {
  const credit = {
    kind: "credit_day" as const,
    session_id: "n1",
    date: "2026-12-08",
    start_time: "21:30",
    end_time: "23:20",
  };
  const unconfirmed = {
    kind: "unconfirmed" as const,
    session_id: "u1",
    date: "2026-12-09",
    start_time: "18:00",
    end_time: "18:40",
  };
  it("asks which day an Einsatz over 22:00 is credited to", async () => {
    const { el } = await mount(week({}, { einsatz_questions: [credit] }));
    const line = q(el, "[data-einsatz-question=n1]")!;
    expect(t(q(el, ".questions h2"))).toBe("Offene Fragen");
    expect(t(line)).toContain("Einsatz Di 21:30–23:20 anrechnen?");
    expect(
      qa(el, "[data-einsatz-question=n1] button").map((b) => t(b).trim()),
    ).toEqual(["Dienstag", "Mittwoch", "Nicht anrechnen"]);
  });
  it("sends the chosen day or the refusal", async () => {
    for (const [action, data] of [
      ["credit-first", { session_id: "n1", credit_next_day: false }],
      ["credit-next", { session_id: "n1", credit_next_day: true }],
      ["credit-none", { session_id: "n1", no_credit: true }],
    ] as const) {
      document.body.innerHTML = "";
      const { el, hass } = await mount(
        week({}, { einsatz_questions: [credit] }),
      );
      await press(el, `[data-action=${action}]`);
      expect(calls(hass)).toEqual([["edit_einsatz", data]]);
    }
  });
  it("offers to confirm or delete an unconfirmed Einsatz", async () => {
    const { el, hass } = await mount(
      week({}, { einsatz_questions: [unconfirmed] }),
    );
    expect(t(q(el, "[data-einsatz-question=u1]"))).toContain(
      "Einsatz Mi 18:00–18:40 ist unbestätigt",
    );
    await press(el, "[data-einsatz-question=u1] [data-action=confirm-einsatz]");
    expect(hass.callWS).toHaveBeenCalledWith({
      type: "arbeitszeit/confirm_session",
      session_id: "u1",
    });
  });
  it("deletes an unconfirmed Einsatz only after a confirmation", async () => {
    const { el, hass } = await mount(
      week({}, { einsatz_questions: [unconfirmed] }),
    );
    await press(el, "[data-action=delete-einsatz]");
    expect(calls(hass)).toEqual([]);
    await press(el, "[data-action=cancel-delete]");
    expect(calls(hass)).toEqual([]);
    await press(el, "[data-action=delete-einsatz]");
    await press(el, "[data-action=confirm-delete]");
    expect(calls(hass)).toEqual([["delete_session", { session_id: "u1" }]]);
  });
  it("shows what was credited of what the Einsatz lasted", async () => {
    const call = session("e1", {
      kind: "einsatz",
      date: "2026-12-09",
      credit_date: "2026-12-09",
      credited_h: 43 / 60,
      lasted_h: 88 / 60,
    });
    const { el } = await mount(week({ 2: { sessions: [call] } }));
    await open(el);
    expect(t(q(el, "[data-session=e1]"))).toContain(
      "angerechnet 0:43 von 1:28",
    );
  });
  it.each([
    ["credited in full", { credited_h: 1, lasted_h: 1 }],
    ["declined", { credited_h: 0, lasted_h: 1, no_credit: true }],
    ["still undecided", { credited_h: 0, lasted_h: 1, credit_date: null }],
    ["unconfirmed", { credited_h: 0, lasted_h: 1, confirmed: false }],
    ["not an Einsatz", { kind: "work", credited_h: null, lasted_h: null }],
  ])("says nothing about the credit of an Einsatz %s", async (_name, over) => {
    const call = session("e1", {
      kind: "einsatz",
      date: "2026-12-09",
      credit_date: "2026-12-09",
      ...over,
    });
    const { el } = await mount(week({ 2: { sessions: [call] } }));
    await open(el);
    expect(t(q(el, "[data-session=e1]"))).not.toContain("angerechnet");
  });
});

describe("the week", () => {
  it("names a holiday on its day", async () => {
    const { el } = await mount(
      week({ 3: { holiday: "Neujahr", target_h: 0 } }),
    );
    expect(t(q(el, '[data-day="2026-12-10"]'))).toContain("Neujahr");
    expect(t(q(el, '[data-day="2026-12-11"]'))).not.toContain("Neujahr");
  });
  it("shows today's hours without what is left", async () => {
    const { el } = await mount(week({ 2: { worked_h: 6 + 10 / 60 } }));
    const today = t(q(el, '[data-day="2026-12-09"]'));
    expect(today).toContain("6:10");
    expect(today).not.toContain("noch");
  });
  it("labels today's row and marks it as the current date", async () => {
    const { el } = await mount(week());
    const today = q(el, '[data-day="2026-12-09"]')!;
    expect(t(today)).toContain("heute");
    expect(today.getAttribute("aria-current")).toBe("date");
    const before = q(el, '[data-day="2026-12-08"]')!;
    expect(t(before)).not.toContain("heute");
    expect(before.hasAttribute("aria-current")).toBe(false);
  });
  it("keeps a number and its unit together", async () => {
    const { el } = await mount(week());
    const totals = raw(q(el, ".totals"));
    expect(totals).toContain("35:00\u00a0h");
    const open = raw(q(el, "[data-to-enter]"));
    expect(open).toContain("3:25\u00a0h");
    expect(totals + open).not.toMatch(/\d h/);
  });
});

describe("removing absences", () => {
  const trip = { first: "2026-12-03", last: "2026-12-08", days: 4 };
  async function entry(range: typeof trip | null) {
    const mounted = await mount(
      week({ 2: { absence: "urlaub", absence_range: range } }),
    );
    await open(mounted.el);
    await press(mounted.el, "[data-action=add]");
    await press(mounted.el, "[data-action=add-absence]");
    return mounted;
  }
  it("offers the whole range next to the single day", async () => {
    const { el } = await entry(trip);
    expect(t(q(el, "[data-action=remove]")).trim()).toBe("Entfernen");
    expect(t(q(el, "[data-action=remove-range]")).trim()).toBe(
      "Ganzen Zeitraum entfernen",
    );
  });
  it("offers it for a single day alone not at all", async () => {
    const { el } = await entry(null);
    expect(q(el, "[data-action=remove-range]")).toBeNull();
  });
  it("names first day, last day and the number of days before removing", async () => {
    const { el, hass } = await entry(trip);
    await press(el, "[data-action=remove-range]");
    expect(t(q(el, "[data-remove-range]"))).toContain(
      "4 Tage vom 03.12. bis 08.12. entfernen?",
    );
    expect(calls(hass)).toEqual([]);
    await press(el, "[data-action=confirm-remove-range]");
    expect(calls(hass)).toEqual([
      ["delete_absence", { date: "2026-12-09", whole_range: true }],
    ]);
  });
  it("still removes the single day with its own confirmation", async () => {
    const { el, hass } = await entry(trip);
    await press(el, "[data-action=remove]");
    await press(el, "[data-action=confirm-remove]");
    expect(calls(hass)).toEqual([["delete_absence", { date: "2026-12-09" }]]);
  });
  it("lets the user step back from the range", async () => {
    const { el, hass } = await entry(trip);
    await press(el, "[data-action=remove-range]");
    await press(el, "[data-action=cancel-remove-range]");
    expect(q(el, "[data-remove-range]")).toBeNull();
    expect(calls(hass)).toEqual([]);
  });
  it("calls the entry Abwesenheit oder Bürotag", async () => {
    const { el } = await mount(week());
    await open(el);
    await press(el, "[data-action=add]");
    expect(t(q(el, "[data-action=add-absence]")).trim()).toBe(
      "Abwesenheit oder Bürotag",
    );
  });
});

describe("hours fields", () => {
  const preview = (el: Panel) => q(el, "[data-preview]");
  it("shows the employer's hours of an Einsatz", async () => {
    const call = session("e1", { kind: "einsatz", date: "2026-12-09" });
    const { el } = await mount(week({ 2: { sessions: [call] } }));
    await open(el);
    await press(el, "[data-session=e1]");
    type(el, "hours", "0,75");
    await settle(el);
    expect(t(preview(el))).toBe("= 0:45 h");
  });
});

describe("saved and refused", () => {
  const status = (el: Panel) => qa(el, "[data-notice]");
  it("says Gespeichert in the open day where the user acted", async () => {
    const { el } = await mount(week());
    await open(el);
    await press(el, "[data-action=add]");
    await press(el, "[data-action=add-work]");
    type(el, "start", "08:00");
    type(el, "end", "09:00");
    await press(el, "[data-action=save]");
    const shown = status(el).filter((n) => n.textContent!.trim());
    expect(shown.map((n) => t(n).trim())).toEqual(["Gespeichert"]);
    expect(shown[0].closest("[data-detail]")).not.toBeNull();
    expect(shown[0].getAttribute("role")).toBe("status");
  });
  it("shows one error at a time at the top, never two", async () => {
    const data = week({}, {});
    data.pending_breaks = [
      {
        id: "b1",
        session_id: "s1",
        date: "2026-12-07",
        start_time: "10:00",
        end_time: "10:30",
      },
    ];
    const { el, hass } = await mount(data);
    hass.callWS.mockImplementation(async (msg: Record<string, unknown>) => {
      if (msg.type === "arbeitszeit/week") throw new Error("Keine Verbindung");
      throw new Error("Abgelehnt");
    });
    hass.changed();
    await settle(el);
    await press(el, "[data-action=deduct]");
    expect(qa(el, "[data-error]")).toHaveLength(1);
  });
  it("shows an error of a form above its buttons and only once", async () => {
    const { el } = await mount(week());
    await open(el);
    await press(el, "[data-action=add]");
    await press(el, "[data-action=add-work]");
    type(el, "start", "x");
    type(el, "end", "y");
    await press(el, "[data-action=save]");
    const errors = qa(el, "[data-error]");
    expect(errors).toHaveLength(1);
    expect(
      errors[0].compareDocumentPosition(q(el, "[data-action=save]")!) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(input(el, "start")).not.toBeNull();
  });
});

describe("opening the CSV of a reported month", () => {
  const visit = (query: string) =>
    window.history.replaceState(null, "", `/arbeitszeit${query}`);
  it("opens the menu with that month as the period", async () => {
    visit("?csv=2026-11");
    const { el, hass } = await mount(week());
    expect(input(el, "export-from").value).toBe("2026-11-01");
    expect(input(el, "export-to").value).toBe("2026-11-30");
    click(el, "[data-action=export]");
    await settle(el);
    expect(hass.callWS).toHaveBeenCalledWith({
      type: "arbeitszeit/export",
      period: "custom",
      from: "2026-11-01",
      to: "2026-11-30",
    });
  });
  it("knows a leap February", async () => {
    visit("?csv=2028-02");
    const { el } = await mount(week());
    expect(input(el, "export-to").value).toBe("2028-02-29");
  });
  it.each(["?csv=abc", "?csv=2026-13", "?csv=", ""])(
    "ignores %j",
    async (query) => {
      visit(query);
      const { el } = await mount(week());
      expect(q(el, "[data-field=export-period]")).toBeNull();
    },
  );
});

describe("reviewed details", () => {
  const visit = (query: string) =>
    window.history.replaceState(null, "", `/arbeitszeit${query}`);
  const focused = (el: HTMLElement) =>
    el.shadowRoot!.activeElement as HTMLElement | null;
  const unconfirmed = (id: string, date = "2026-12-09") => ({
    kind: "unconfirmed" as const,
    session_id: id,
    date,
    start_time: "18:00",
    end_time: "18:40",
  });
  const credit = (date: string) => ({
    kind: "credit_day" as const,
    session_id: "n1",
    date,
    start_time: "21:30",
    end_time: "23:20",
  });

  it("opens the CSV of a month when the panel is already open", async () => {
    visit("");
    const { el } = await mount(week());
    expect(q(el, "[data-field=export-period]")).toBeNull();
    visit("?csv=2026-11");
    window.dispatchEvent(new Event("location-changed"));
    await settle(el);
    expect(input(el, "export-from").value).toBe("2026-11-01");
    expect(input(el, "export-to").value).toBe("2026-11-30");
  });
  it("stops listening for it once the panel is gone", async () => {
    visit("");
    const { el } = await mount(week());
    el.remove();
    visit("?csv=2026-11");
    window.dispatchEvent(new Event("location-changed"));
    expect(q(el, "[data-field=export-period]")).toBeNull();
  });

  it("goes back to the Löschen of the same question after Nein", async () => {
    const { el } = await mount(
      week({}, { einsatz_questions: [unconfirmed("u1"), unconfirmed("u2")] }),
    );
    await press(el, "[data-einsatz-question=u2] [data-action=delete-einsatz]");
    expect(focused(el)?.dataset.action).toBe("cancel-delete");
    await press(el, "[data-einsatz-question=u2] [data-action=cancel-delete]");
    expect(focused(el)?.dataset.action).toBe("delete-einsatz");
    expect(
      focused(el)
        ?.closest("[data-einsatz-question]")
        ?.getAttribute("data-einsatz-question"),
    ).toBe("u2");
  });
  it("moves the focus on to the next question once one is answered", async () => {
    const both = week(
      {},
      { einsatz_questions: [unconfirmed("u1"), unconfirmed("u2")] },
    );
    const { el, hass } = await mount(both);
    hass.callWS.mockImplementation(async (msg: Record<string, unknown>) =>
      msg.type === "arbeitszeit/week"
        ? { ...both, einsatz_questions: [unconfirmed("u2")] }
        : {},
    );
    await press(el, "[data-einsatz-question=u1] [data-action=confirm-einsatz]");
    expect(q(el, "[data-einsatz-question=u1]")).toBeNull();
    expect(
      focused(el)
        ?.closest("[data-einsatz-question]")
        ?.getAttribute("data-einsatz-question"),
    ).toBe("u2");
  });
  it("moves the focus to the day of the last question once it is answered", async () => {
    const one = week(
      {},
      { einsatz_questions: [unconfirmed("u1", "2026-12-08")] },
    );
    const { el, hass } = await mount(one);
    hass.callWS.mockImplementation(async (msg: Record<string, unknown>) =>
      msg.type === "arbeitszeit/week" ? { ...one, einsatz_questions: [] } : {},
    );
    await press(el, "[data-einsatz-question=u1] [data-action=confirm-einsatz]");
    expect(focused(el)?.dataset.day).toBe("2026-12-08");
  });
  it("keeps the focus on a question whose answer was refused", async () => {
    const one = week({}, { einsatz_questions: [unconfirmed("u1")] });
    const { el, hass } = await mount(one);
    hass.callWS.mockRejectedValueOnce(new Error("Abgelehnt"));
    await press(el, "[data-einsatz-question=u1] [data-action=confirm-einsatz]");
    expect(q(el, "[data-einsatz-question=u1]")).not.toBeNull();
    expect(focused(el)?.dataset.day).toBeUndefined();
  });

  it("flags a missing credit day only where the question is asked", async () => {
    const call = (id: string, over = {}) =>
      session(id, {
        kind: "einsatz",
        date: "2026-12-08",
        crosses_cutoff: true,
        credit_date: null,
        ...over,
      });
    const { el } = await mount(
      week({
        1: { sessions: [call("c", { credit_question: false })] },
        2: {
          sessions: [call("d", { date: "2026-12-09", credit_question: true })],
        },
      }),
    );
    expect(t(q(el, '[data-day="2026-12-08"]'))).not.toContain(
      "Anrechnungstag fehlt",
    );
    expect(t(q(el, '[data-day="2026-12-09"]'))).toContain(
      "Anrechnungstag fehlt",
    );
  });

  it("names the date of an Einsatz question older than six days", async () => {
    const { el } = await mount(
      week({}, { einsatz_questions: [credit("2026-12-03")] }),
    );
    expect(t(q(el, "[data-einsatz-question=n1]"))).toContain(
      "Einsatz Do 21:30–23:20 anrechnen?",
    );
    document.body.innerHTML = "";
    const older = await mount(
      week({}, { einsatz_questions: [credit("2026-12-02")] }),
    );
    expect(t(q(older.el, "[data-einsatz-question=n1]"))).toContain(
      "Einsatz Mi 02.12. 21:30–23:20 anrechnen?",
    );
  });
  it("names the year of an old Einsatz question from another year", async () => {
    const { el } = await mount(
      week({}, { einsatz_questions: [credit("2025-12-30")] }),
    );
    expect(t(q(el, "[data-einsatz-question=n1]"))).toContain(
      "Einsatz Di 30.12.2025 21:30–23:20 anrechnen?",
    );
  });
});
