import { beforeEach, describe, expect, it, vi } from "vitest";
import "../src/main";
import type { Hass, WeekData } from "../src/types";
import {
  WEEK,
  click,
  day,
  fakeHass,
  q,
  session,
  settle,
  text,
  type,
} from "./fixtures";
const PANEL_WEEK: WeekData = {
  ...WEEK,
  totals: { worked_h: 7.5, credit_h: 0, target_h: 35, delta_h: -27.5 },
  days: [
    day(0, { worked_h: 4, sessions: [session("s1")] }),
    ...[1, 2, 3, 4, 5, 6].map((i) => day(i)),
  ],
  forms: { sitzung_nachtragen: "script.late" },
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
function field(el: HTMLElement, name: string): HTMLInputElement {
  const node = q(el, `[data-field=${name}]`);
  expect(node, `no field ${name}`).not.toBeNull();
  return node as HTMLInputElement;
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
  it("asks for the current week and shows its days with times and Soll/Ist", async () => {
    const hass = panelHass();
    const el = await mount(hass);
    expect(hass.callWS).toHaveBeenCalledWith({ type: "arbeitszeit/week" });
    const shown = text(el);
    expect(shown).toContain("KW 50");
    expect(shown).toContain("08:00");
    expect(shown).toContain("12:00");
    expect(shown).toContain("4:00");
    expect(shown).toContain("7:00");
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
    hass.callService.mockRejectedValueOnce(validationError);
    const el = await mount(hass);
    click(el, "[data-session=s1] [data-action=edit]");
    await settle(el);
    const start = field(el, "start");
    const save = async (value: string) => {
      start.value = value;
      start.dispatchEvent(new Event("input"));
      click(el, "[data-action=save]");
      await settle(el);
    };
    await save("viertel nach");
    expect(hass.callService).not.toHaveBeenCalled();
    errorText(el);
    await save("07:00");
    expect(errorText(el)).toBe(
      "Die Sitzung überschneidet sich mit einer anderen Sitzung",
    );
    await save("08:15");
    expect(hass.callService).toHaveBeenLastCalledWith(
      "arbeitszeit",
      "edit_session",
      {
        session_id: "s1",
        start: "2026-12-07 08:15:00",
      },
    );
  });
  it("deletes a session after confirmation", async () => {
    const hass = panelHass();
    const el = await mount(hass);
    click(el, "[data-session=s1] [data-action=delete]");
    await settle(el);
    expect(hass.callService).not.toHaveBeenCalled();
    click(el, "[data-action=confirm-delete]");
    await settle(el);
    expect(hass.callService).toHaveBeenCalledWith(
      "arbeitszeit",
      "delete_session",
      {
        session_id: "s1",
      },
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
  it("opens a form script in the more-info dialog", async () => {
    const hass = panelHass();
    const el = await mount(hass);
    const opened = vi.fn();
    el.addEventListener("hass-more-info", (e) =>
      opened((e as CustomEvent).detail),
    );
    click(el, "[data-form=sitzung_nachtragen]");
    expect(opened).toHaveBeenCalledWith({ entityId: "script.late" });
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
    click(el, "[data-session=n1] [data-action=edit]");
    await settle(el);
    const end = field(el, "end");
    end.value = "00:50";
    end.dispatchEvent(new Event("input"));
    click(el, "[data-action=save]");
    await settle(el);
    expect(hass.callService).toHaveBeenCalledWith(
      "arbeitszeit",
      "edit_session",
      {
        session_id: "n1",
        end: "2026-12-09 00:50:00",
      },
    );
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
    function choose(el: HTMLElement, value: string) {
      const select = field(el, "export-period") as unknown as HTMLSelectElement;
      select.value = value;
      select.dispatchEvent(new Event("change"));
    }
    it("creates this month's export and downloads it through the signed path", async () => {
      const hass = exportHass();
      const el = await mount(hass);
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
      click(el, "[data-action=export]");
      await settle(el);
      expect(errorText(el)).toContain("keine Tage");
      expect(downloads).toEqual([]);
    });
  });
});
