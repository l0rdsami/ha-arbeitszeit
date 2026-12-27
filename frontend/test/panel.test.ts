import { beforeEach, describe, expect, it, vi } from "vitest";
import "../src/main";
import type { Hass, WeekData } from "../src/types";
import {
  WEEK,
  click,
  day,
  fakeHass,
  input,
  openSession,
  press,
  saves,
  q,
  session,
  settle,
  text,
  type,
} from "./fixtures";
const PANEL_WEEK: WeekData = {
  ...WEEK,
  totals: { worked_h: 7.5, credit_h: 0, target_h: 35 },
  days: [
    day(0, { worked_h: 4, sessions: [session("s1")] }),
    ...[1, 2, 3, 4, 5, 6].map((i) => day(i)),
  ],
};
const GERMAN: Record<string, string> = {
  "component.arbeitszeit.exceptions.session_overlap.message":
    "Die Sitzung überschneidet sich mit einer anderen Sitzung",
};
const validationError = {
  code: "service_validation_error",
  message: "Validation error: The session overlaps an existing session",
  translation_domain: "arbeitszeit",
  translation_key: "session_overlap",
  translation_placeholders: {},
};
const panelHass = (week: WeekData = PANEL_WEEK) =>
  fakeHass({ "arbeitszeit/week": week }, {}, GERMAN);
async function mount(hass: Hass) {
  const el = document.createElement("arbeitszeit-panel") as HTMLElement & {
    hass: Hass;
    narrow: boolean;
    updateComplete: Promise<boolean>;
  };
  el.hass = hass;
  document.body.appendChild(el);
  await settle(el);
  return el;
}
function errorText(el: HTMLElement): string {
  const node = q(el, "[data-error]");
  expect(node, "no error shown").not.toBeNull();
  return node!.textContent ?? "";
}
beforeEach(() => {
  document.body.innerHTML = "";
});
describe("the panel", () => {
  it("asks for the current week and shows its figures", async () => {
    const hass = panelHass();
    const el = await mount(hass);
    expect(hass.callWS).toHaveBeenCalledWith({ type: "arbeitszeit/week" });
    const shown = text(el);
    expect(shown).toContain("7.–13. Dezember");
    expect(shown).toContain("8:15 h gearbeitet");
    expect(shown).toContain("von 35:00 h");
    expect(shown).not.toContain("Saldo");
  });
  it("navigates to the previous week", async () => {
    const hass = panelHass();
    const el = await mount(hass);
    click(el, "[data-action=prev-week]");
    await settle(el);
    expect(hass.callWS).toHaveBeenLastCalledWith({
      type: "arbeitszeit/week",
      week_start: "2026-11-30",
    });
  });
  it("edits a session with exact times, refusing bad input first", async () => {
    const hass = panelHass();
    const el = await mount(hass);
    await openSession(el, "2026-12-07", "s1");
    const save = async (value: string) => {
      type(el, "start", value);
      await press(el, "[data-action=save]");
    };
    await save("viertel nach");
    expect(saves(hass)).toEqual([]);
    errorText(el);
    hass.callWS.mockRejectedValueOnce(validationError);
    await save("07:00");
    expect(errorText(el)).toBe(
      "Die Sitzung überschneidet sich mit einer anderen Sitzung",
    );
    expect(input(el, "start").value).toBe("07:00");
    await save("08:15");
    expect(saves(hass).at(-1)).toEqual({
      session_id: "s1",
      start: "2026-12-07 08:15:00",
    });
  });
  it("deletes a session after confirmation", async () => {
    const hass = panelHass();
    const el = await mount(hass);
    await openSession(el, "2026-12-07", "s1");
    await press(el, "[data-action=delete]");
    expect(hass.callService).not.toHaveBeenCalled();
    await press(el, "[data-action=confirm-delete]");
    expect(hass.callService).toHaveBeenCalledWith(
      "arbeitszeit",
      "delete_session",
      { session_id: "s1" },
      undefined,
      false,
    );
  });
  it("answers a break question over the websocket", async () => {
    const hass = panelHass();
    const el = await mount(hass);
    click(el, "[data-break=b1] [data-action=deduct]");
    await settle(el);
    expect(hass.callWS).toHaveBeenCalledWith({
      type: "arbeitszeit/answer_break",
      break_id: "b1",
      deduct: true,
    });
  });
  const asking = (kind: "away" | "check", since = "12:05"): WeekData => ({
    ...PANEL_WEEK,
    pending_breaks: [],
    question: { kind, session_id: "s1", asked: 1766000000, since },
  });
  it("asks the away question under open questions", async () => {
    const el = await mount(panelHass(asking("away")));
    expect(text(el)).toContain("Offene Fragen");
    expect(text(el)).toContain("Weg seit 12:05. Arbeitszeit beenden?");
    expect(text(el)).toContain("Als ich gegangen bin (12:05)");
    expect(text(el)).toContain("Jetzt");
    expect(text(el)).toContain("Weiterarbeiten");
  });
  it.each([
    ["stop-left", "stop_left"],
    ["stop-now", "stop_now"],
    ["continue", "continue"],
  ])("answers the away question with %s like a tap", async (action, answer) => {
    const hass = panelHass(asking("away"));
    const el = await mount(hass);
    hass.callWS.mockClear();
    click(el, `[data-question] [data-action=${action}]`);
    await settle(el);
    expect(hass.callWS).toHaveBeenCalledWith({
      type: "arbeitszeit/answer_question",
      answer,
      session_id: "s1",
      asked: 1766000000,
    });
  });
  it("asks the sofa question with its two answers", async () => {
    const hass = panelHass(asking("check", "18:00"));
    const el = await mount(hass);
    expect(text(el)).toContain("Arbeitszeit läuft seit 18:00. Noch dabei?");
    expect(q(el, "[data-question] [data-action=stop-left]")).toBeNull();
    hass.callWS.mockClear();
    click(el, "[data-question] [data-action=stop-now]");
    await settle(el);
    expect(hass.callWS).toHaveBeenCalledWith({
      type: "arbeitszeit/answer_question",
      answer: "stop_now",
      session_id: "s1",
      asked: 1766000000,
    });
  });
  it("puts focus on the status after answering a question", async () => {
    const hass = panelHass(asking("away"));
    const el = await mount(hass);
    click(el, "[data-question] [data-action=continue]");
    await settle(el);
    expect(
      (el.shadowRoot!.activeElement as HTMLElement | null)?.dataset.status,
    ).toBeDefined();
  });
  it("shows a break question and the away question together", async () => {
    const el = await mount(
      panelHass({
        ...asking("away"),
        pending_breaks: PANEL_WEEK.pending_breaks,
      }),
    );
    expect(q(el, "[data-break=b1]")).not.toBeNull();
    expect(q(el, "[data-question]")).not.toBeNull();
  });
  it.each([
    ["war-arbeit", true],
    ["war-pause", false],
  ])("asks about time not counted: %s", async (action, work) => {
    const hass = panelHass({
      ...PANEL_WEEK,
      pending_breaks: [],
      gaps: [{ session_id: "s2", previous_id: "s1", times: "12:03–13:32" }],
    });
    const el = await mount(hass);
    expect(text(el)).toContain("12:03–13:32 nicht gezählt. War das Arbeit?");
    hass.callWS.mockClear();
    click(el, `[data-gap=s2] [data-action=${action}]`);
    await settle(el);
    expect(hass.callWS).toHaveBeenCalledWith({
      type: "arbeitszeit/answer_gap",
      session_id: "s2",
      previous_id: "s1",
      work,
    });
  });
  it("shows no section without a question", async () => {
    const el = await mount(panelHass({ ...PANEL_WEEK, pending_breaks: [] }));
    expect(text(el)).not.toContain("Offene Fragen");
  });
  it("says so when the question was answered elsewhere meanwhile", async () => {
    const hass = panelHass(asking("away"));
    const el = await mount(hass);
    hass.callWS.mockRejectedValueOnce({
      code: "not_found",
      message: "Diese Frage ist nicht mehr offen.",
    });
    click(el, "[data-question] [data-action=continue]");
    await settle(el);
    expect(text(el)).toContain("Diese Frage ist nicht mehr offen.");
  });
  it("says so when the data cannot be loaded", async () => {
    const hass = panelHass();
    hass.callWS.mockRejectedValue({
      code: "not_loaded",
      message: "Arbeitszeit ist nicht geladen.",
    });
    const el = await mount(hass);
    expect(errorText(el)).toContain("Arbeitszeit ist nicht geladen.");
  });
});
describe("edits and refresh", () => {
  it("edits the end of a session that ran past midnight on its own day", async () => {
    const night = structuredClone(PANEL_WEEK);
    night.days[1].sessions = [
      session("n1", {
        kind: "einsatz",
        date: "2026-12-08",
        start_time: "23:30",
        end_date: "2026-12-09",
        end_time: "00:40",
      }),
    ];
    const hass = panelHass(night);
    const el = await mount(hass);
    await openSession(el, "2026-12-08", "n1");
    type(el, "end", "00:50");
    await press(el, "[data-action=save]");
    expect(saves(hass)).toEqual([
      { session_id: "n1", end: "2026-12-09 00:50:00" },
    ]);
  });
  it("reloads when the integration says the data changed", async () => {
    const hass = panelHass();
    const el = await mount(hass);
    expect(hass.connection.subscribeMessage).toHaveBeenCalledWith(
      expect.any(Function),
      { type: "arbeitszeit/subscribe" },
    );
    hass.callWS.mockClear();
    hass.changed();
    await settle(el);
    expect(hass.callWS).toHaveBeenCalledWith({ type: "arbeitszeit/week" });
  });
  describe("the CSV download", () => {
    const EXPORT = {
      url: "/api/arbeitszeit/export/arbeitszeit_2026-12-01_2026-12-09.csv?authSig=abc",
      name: "arbeitszeit_2026-12-01_2026-12-09.csv",
    };
    const downloads: { href: string; download: string }[] = [];
    beforeEach(() => {
      downloads.length = 0;
      vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(
        function (this: HTMLAnchorElement) {
          downloads.push({
            href: this.getAttribute("href") ?? "",
            download: this.download,
          });
        },
      );
    });
    const exportHass = (failing: Record<string, unknown> = {}) =>
      fakeHass(
        { "arbeitszeit/week": PANEL_WEEK, "arbeitszeit/export": EXPORT },
        failing,
        GERMAN,
      );
    async function openMenu(el: Awaited<ReturnType<typeof mount>>) {
      await press(el, "[data-action=menu]");
    }
    function choose(el: HTMLElement, value: string) {
      const select = input(el, "export-period") as unknown as HTMLSelectElement;
      select.value = value;
      select.dispatchEvent(new Event("change"));
    }
    it("creates this month's export and downloads it through the signed path", async () => {
      const hass = exportHass();
      const el = await mount(hass);
      await openMenu(el);
      expect(text(el)).toContain("CSV herunterladen");
      click(el, "[data-action=export]");
      await settle(el);
      expect(hass.callWS).toHaveBeenCalledWith({
        type: "arbeitszeit/export",
        period: "this_month",
      });
      expect(downloads).toEqual([{ href: EXPORT.url, download: EXPORT.name }]);
    });
    it("sends the chosen period", async () => {
      const hass = exportHass();
      const el = await mount(hass);
      await openMenu(el);
      choose(el, "last_year");
      await settle(el);
      click(el, "[data-action=export]");
      await settle(el);
      expect(hass.callWS).toHaveBeenCalledWith({
        type: "arbeitszeit/export",
        period: "last_year",
      });
    });
    it("asks for the first and last day only for a custom period", async () => {
      const hass = exportHass();
      const el = await mount(hass);
      await openMenu(el);
      expect(q(el, "[data-field=export-from]")).toBeNull();
      choose(el, "custom");
      await settle(el);
      type(el, "export-from", "2026-11-03");
      type(el, "export-to", "2026-11-20");
      click(el, "[data-action=export]");
      await settle(el);
      expect(hass.callWS).toHaveBeenCalledWith({
        type: "arbeitszeit/export",
        period: "custom",
        from: "2026-11-03",
        to: "2026-11-20",
      });
    });
    it("leaves empty dates out of the request and shows the German refusal", async () => {
      const hass = exportHass({
        "arbeitszeit/export": {
          code: "export_failed",
          message: "Für einen eigenen Zeitraum bitte „von“ und „bis“ angeben.",
        },
      });
      const el = await mount(hass);
      await openMenu(el);
      choose(el, "custom");
      await settle(el);
      type(el, "export-from", "2026-11-03");
      click(el, "[data-action=export]");
      await settle(el);
      expect(hass.callWS).toHaveBeenCalledWith({
        type: "arbeitszeit/export",
        period: "custom",
        from: "2026-11-03",
      });
      expect(errorText(el)).toContain("„von“ und „bis“");
      expect(downloads).toEqual([]);
    });
    it("shows the refusal and downloads nothing", async () => {
      const hass = exportHass({
        "arbeitszeit/export": {
          code: "export_failed",
          message: "Für diesen Zeitraum gibt es keine Tage.",
        },
      });
      const el = await mount(hass);
      await openMenu(el);
      click(el, "[data-action=export]");
      await settle(el);
      expect(errorText(el)).toContain("keine Tage");
      expect(downloads).toEqual([]);
    });
  });
});
describe("the connection of the panel", () => {
  it("ends when the panel is left and starts again when it returns", async () => {
    const hass = panelHass();
    const el = await mount(hass);
    const before = hass.subscribeMessage.mock.calls.length;
    el.remove();
    await settle(el);
    expect(hass.unsubscribe).toHaveBeenCalledTimes(before);
    document.body.appendChild(el);
    await settle(el);
    expect(hass.subscribeMessage).toHaveBeenCalledTimes(before * 2);
  });
  it("keeps the view and what is typed when a reload fails", async () => {
    const hass = panelHass();
    const el = await mount(hass);
    await openSession(el, "2026-12-07", "s1");
    type(el, "note", "halb");
    hass.callWS.mockRejectedValue({ message: "Verbindung weg" });
    hass.changed();
    await settle(el);
    expect(q(el, "[data-unavailable]")).toBeNull();
    expect(errorText(el)).toContain("Verbindung weg");
    expect((q(el, "[data-field=note]") as HTMLInputElement).value).toBe("halb");
  });
});
