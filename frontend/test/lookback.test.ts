import { beforeEach, describe, expect, it, vi } from "vitest";
import "../src/main";
import type { Hass, OverviewData, OverviewWeek, WeekData } from "../src/types";
import { WEEK, day, fakeHass, q, qa, settle, t, text } from "./fixtures";

const row = (
  week_start: string,
  over: Partial<OverviewWeek> = {},
): OverviewWeek => ({
  week_start,
  worked_h: 8,
  booked_h: 8,
  open_h: 0,
  calls: 0,
  off: null,
  ...over,
});
const OVERVIEW: OverviewData = {
  today: "2026-12-09",
  start_date: "2026-10-07",
  weeks: [
    row("2026-10-05", { worked_h: 6, booked_h: null, open_h: 6 }),
    row("2026-10-12"),
    row("2026-10-19"),
    row("2026-10-26"),
    row("2026-11-02", {
      worked_h: 10,
      booked_h: 9 + 1 / 60,
      open_h: 59 / 60,
    }),
    row("2026-11-09", { worked_h: 10, booked_h: 10.8, open_h: -0.8 }),
    row("2026-11-16", { calls: 1 }),
    row("2026-11-23", {
      worked_h: 0,
      booked_h: null,
      off: "urlaub",
    }),
    row("2026-11-30", { worked_h: 0, booked_h: null }),
    row("2026-12-07", { worked_h: 8.25, booked_h: null, open_h: 8.25 }),
  ],
};
const weekOf = (monday: string, over: Partial<WeekData> = {}): WeekData => {
  const end = new Date(`${monday}T12:00:00Z`);
  end.setUTCDate(end.getUTCDate() + 6);
  const at = (i: number) => {
    const d = new Date(`${monday}T12:00:00Z`);
    d.setUTCDate(d.getUTCDate() + i);
    return d.toISOString().slice(0, 10);
  };
  return {
    ...WEEK,
    week_start: monday,
    week_end: end.toISOString().slice(0, 10),
    pending_breaks: [],
    days: [0, 1, 2, 3, 4, 5, 6].map((i) => day(i, { date: at(i) })),
    booking: {
      week_start: monday,
      recorded_h: 8,
      entries: [],
      booked_h: null,
      open_h: 8,
      before: null,
    },
    ...over,
  };
};
type Panel = HTMLElement & {
  hass: Hass;
  updateComplete: Promise<boolean>;
};
function panelHass(overview: OverviewData = OVERVIEW, current?: WeekData) {
  const hass = fakeHass({ "arbeitszeit/overview": overview });
  const rest = hass.callWS.getMockImplementation() as (
    msg: Record<string, unknown>,
  ) => Promise<unknown>;
  hass.callWS.mockImplementation(async (msg: Record<string, unknown>) =>
    msg.type === "arbeitszeit/week"
      ? structuredClone(
          msg.week_start
            ? weekOf(msg.week_start as string)
            : (current ?? weekOf("2026-12-07")),
        )
      : rest(msg),
  );
  return hass;
}
async function mount(hass: Hass) {
  const el = document.createElement("arbeitszeit-panel") as Panel;
  el.hass = hass;
  document.body.appendChild(el);
  await settle(el);
  return el;
}
const overview = (el: Panel) => q(el, "arbeitszeit-overview") as Panel;
async function tap(el: Panel, node: HTMLElement | null) {
  expect(node, "nothing to tap").not.toBeNull();
  node!.click();
  await settle(el);
  if (overview(el)) await settle(overview(el));
}
const open = async (el: Panel) =>
  tap(el, q(el, "[data-action=lookback]") as HTMLElement);
const tile = (el: Panel, monday: string) =>
  q(overview(el), `[data-week="${monday}"]`);
const shownWeek = (el: Panel) =>
  q(el, ".weeknav .label")?.textContent?.replace(/\s+/g, " ");
const onOverview = (el: Panel) => overview(el) !== null && !overview(el).hidden;

let stack: unknown[] = [];
beforeEach(() => {
  document.body.innerHTML = "";
  stack = [];
  vi.restoreAllMocks();
  history.replaceState(null, "");
  vi.spyOn(history, "pushState").mockImplementation((state) => {
    stack.push(history.state);
    history.replaceState(state, "");
  });
  vi.spyOn(history, "back").mockImplementation(() => {
    history.replaceState(stack.pop() ?? null, "");
    window.dispatchEvent(new PopStateEvent("popstate"));
  });
});

describe("the look back", () => {
  it("opens a tile when a restored overview loads before the home week", async () => {
    history.replaceState({ arbeitszeit: "overview" }, "");
    const hass = panelHass();
    const load = hass.callWS.getMockImplementation() as (
      msg: Record<string, unknown>,
    ) => Promise<unknown>;
    let resolve!: (week: WeekData) => void;
    const pending = new Promise<WeekData>((done) => (resolve = done));
    hass.callWS.mockImplementation((msg: Record<string, unknown>) =>
      msg.type === "arbeitszeit/week" && !msg.week_start ? pending : load(msg),
    );
    const el = await mount(hass);
    await settle(overview(el));
    await tap(el, tile(el, "2026-11-09"));
    resolve(weekOf("2026-12-07"));
    await settle(el);
    expect(shownWeek(el)).toContain("9.–15. November");
    expect(q(el, "arbeitszeit-week-booking")).not.toBeNull();
  });

  it("returns home before the week arrives", async () => {
    const hass = panelHass();
    const el = await mount(hass);
    await open(el);
    let resolve!: (week: WeekData) => void;
    const pending = new Promise<WeekData>((done) => (resolve = done));
    hass.callWS.mockReturnValueOnce(pending);
    tile(el, "2026-11-09")!.click();
    history.back();
    history.back();
    resolve(weekOf("2026-11-09"));
    await settle(el);
    expect(shownWeek(el)).toContain("7.–13. Dezember");
    expect(q(el, "arbeitszeit-week-booking")).toBeNull();
  });

  it("starts on the normal week after reload", async () => {
    history.replaceState({ arbeitszeit: "detail" }, "");
    const el = await mount(panelHass());
    expect(q(el, "[data-action=to-overview]")).toBeNull();
    expect(q(el, "[data-action=lookback]")).toBeTruthy();
  });

  it("focuses the overview and finished week headings", async () => {
    const el = await mount(panelHass());
    await open(el);
    expect(el.shadowRoot!.activeElement?.textContent?.trim()).toBe("Rückblick");
    await tap(el, tile(el, "2026-10-12"));
    expect(el.shadowRoot!.activeElement?.textContent?.trim()).toBe(
      "Arbeitszeit",
    );
  });

  it.each(["session-editor", "day-entry"])("protects %s input", async (tag) => {
    const el = await mount(panelHass(OVERVIEW, WEEK));
    const action = (name: string) => tap(el, q(el, `[data-action="${name}"]`));
    if (tag === "session-editor") {
      await tap(el, q(el, "[data-day='2026-12-08']"));
      await tap(el, q(el, "[data-session=s3]"));
    } else {
      await action("add");
      await action("add-work");
    }
    const field = q(el, `arbeitszeit-${tag} input`) as HTMLInputElement;
    field.value = "07:13";
    field.dispatchEvent(new Event("input", { bubbles: true }));
    await open(el);
    await tap(el, tile(el, "2026-11-09"));
    expect(text(el)).toContain("Erst speichern oder abbrechen");
    expect(q(el, `arbeitszeit-${tag} input`)).toBe(field);
    expect(field.value).toBe("07:13");
  });

  it("says in the heading how much is open", async () => {
    const el = await mount(panelHass());
    await open(el);
    const shown = text(overview(el));
    expect(shown).toContain("4 Wochen offen");
    expect(shown).toContain("6:59 h fehlen");
    expect(shown).toContain("1 Gutschrift fehlt");
    expect(shown).toContain("Aufgezeichnet seit 7. Oktober 2026");
  });

  it("says that all is entered when nothing is open", async () => {
    const data = {
      ...OVERVIEW,
      weeks: [row("2026-11-30"), row("2026-12-07", { open_h: 8 })],
    };
    const el = await mount(panelHass(data));
    await open(el);
    expect(text(overview(el))).toContain("Alles eingetragen");
    expect(q(overview(el), "[data-action=show-open]")).toBeNull();
    expect(text(overview(el))).not.toContain("fehlen");
  });

  it("gives every week a tile with a word or a sign", async () => {
    const el = await mount(panelHass());
    await open(el);
    const words = (monday: string) => [
      t(tile(el, monday)).trim(),
      tile(el, monday)!.getAttribute("aria-label"),
    ];
    expect(words("2026-12-07")).toEqual([
      "7.–13. läuft",
      "7.–13. Dezember: laufende Woche",
    ]);
    expect(words("2026-10-05")).toEqual([
      "5.–11. fehlt",
      "5.–11. Oktober: fehlt",
    ]);
    expect(words("2026-11-02")[0]).toBe("2.–8. −0:59");
    expect(words("2026-11-09")[0]).toBe("9.–15. +0:48");
    expect(words("2026-11-16")[0]).toBe("16.–22. Einsatz");
    expect(words("2026-11-23")[0]).toBe("23.–29. Urlaub");
    expect(words("2026-11-30")).toEqual([
      "30.–6. –",
      "30. November – 6. Dezember: keine Arbeit",
    ]);
    expect(words("2026-10-26")).toEqual([
      "26.–1. ✓",
      "26. Oktober – 1. November: eingetragen",
    ]);
  });

  it("puts a week into the month of its Friday, newest month first", async () => {
    const el = await mount(panelHass());
    await open(el);
    const months = qa(overview(el), "[data-month]").map((m) => [
      m.dataset.month,
      qa(overview(el), `[data-month="${m.dataset.month}"] [data-week]`).map(
        (w) => w.dataset.week,
      ),
    ]);
    expect(months[0]).toEqual(["2026-12", ["2026-11-30", "2026-12-07"]]);
    expect(months[2]).toEqual([
      "2026-10",
      ["2026-10-05", "2026-10-12", "2026-10-19", "2026-10-26"],
    ]);
    expect(t(q(overview(el), '[data-month="2026-11"] .hours'))).toBe("28 h");
    expect(t(q(overview(el), '[data-year="2026"]')).trim()).toBe(
      "2026 zu Hause 66:15 eingetragen 51:49",
    );
  });

  it("shows twelve months and keeps counting the older ones", async () => {
    const data: OverviewData = {
      ...OVERVIEW,
      start_date: "2025-12-01",
      weeks: [
        row("2025-12-01", { booked_h: null, open_h: 8 }),
        row("2025-12-29"),
        row("2026-12-07"),
      ],
    };
    const el = await mount(panelHass(data));
    await open(el);
    expect(text(overview(el))).toContain("1 Woche offen");
    expect(tile(el, "2025-12-29")).not.toBeNull();
    expect(tile(el, "2025-12-01")).toBeNull();
    await tap(el, q(overview(el), "[data-action=older]"));
    expect(tile(el, "2025-12-01")!.getAttribute("aria-label")).toBe(
      "1.–7. Dezember 2025: fehlt",
    );
    expect(q(overview(el), "[data-action=older]")).toBeNull();
  });

  it("opens the week behind a tile and leads back and on", async () => {
    const hass = panelHass();
    const el = await mount(hass);
    await open(el);
    await tap(el, tile(el, "2026-11-09"));
    expect(shownWeek(el)).toContain("9.–15. November");
    expect(onOverview(el)).toBe(false);
    expect(q(el, "arbeitszeit-week-booking")).not.toBeNull();
    expect(t(q(el, "[data-action=next-open]"))).toContain(
      "Nächste offene: 2.–8. November",
    );
    await tap(el, q(el, "[data-action=next-open]"));
    expect(shownWeek(el)).toContain("2.–8. November");
    await tap(el, q(el, "[data-action=to-overview]"));
    expect(onOverview(el)).toBe(true);
  });

  it("opens the newest open week from the heading", async () => {
    const el = await mount(panelHass());
    await open(el);
    await tap(el, q(overview(el), "[data-action=show-open]"));
    expect(shownWeek(el)).toContain("16.–22. November");
  });

  it("goes back one step with the back button of the browser", async () => {
    const el = await mount(panelHass());
    await open(el);
    await tap(el, tile(el, "2026-10-05"));
    history.back();
    await settle(el);
    expect(onOverview(el)).toBe(true);
    history.back();
    await settle(el);
    expect(onOverview(el)).toBe(false);
    expect(shownWeek(el)).toContain("7.–13. Dezember");
    expect(q(el, "[data-action=to-overview]")).toBeNull();
  });

  it("brings the figures up to date when a week changes elsewhere", async () => {
    const hass = panelHass();
    const el = await mount(hass);
    await open(el);
    const done = {
      ...OVERVIEW,
      weeks: [row("2026-10-05"), row("2026-12-07")],
    };
    const rest = hass.callWS.getMockImplementation() as (
      msg: Record<string, unknown>,
    ) => Promise<unknown>;
    hass.callWS.mockImplementation(async (msg: Record<string, unknown>) =>
      msg.type === "arbeitszeit/overview" ? done : rest(msg),
    );
    hass.changed();
    await settle(el);
    await settle(overview(el));
    expect(text(overview(el))).toContain("Alles eingetragen");
  });

  it("does not throw away typed input by opening another week", async () => {
    const hass = panelHass();
    const el = await mount(hass);
    q(el, "[data-action=book-week]")!.click();
    await settle(el);
    const form = q(el, "arbeitszeit-week-booking") as Panel;
    const field = () => form.querySelector("input") as HTMLInputElement;
    field().value = "7:00";
    field().dispatchEvent(new Event("input", { bubbles: true }));
    await open(el);
    await tap(el, tile(el, "2026-11-09"));
    expect(shownWeek(el)).toContain("7.–13. Dezember");
    expect(text(el)).toContain("Erst speichern oder abbrechen");
    expect(field().value).toBe("7:00");
  });
});

describe("typed input in an opened week", () => {
  it("survives the button for the next open week", async () => {
    const el = await mount(panelHass());
    await open(el);
    await tap(el, tile(el, "2026-11-09"));
    const form = q(el, "arbeitszeit-week-booking") as Panel;
    const field = () => form.querySelector("input") as HTMLInputElement;
    field().value = "7:00";
    field().dispatchEvent(new Event("input", { bubbles: true }));
    await tap(el, q(el, "[data-action=next-open]"));
    expect(shownWeek(el)).toContain("9.–15. November");
    expect(field().value).toBe("7:00");
    expect(text(el)).toContain("Erst speichern oder abbrechen");
    await tap(el, q(el, "arbeitszeit-week-booking [data-action=cancel]"));
    expect(text(el)).not.toContain("Erst speichern oder abbrechen");
  });
});

describe("a finished week", () => {
  it("keeps its figures when it is complete", async () => {
    const week = weekOf("2026-11-30", {
      booking: {
        week_start: "2026-11-30",
        recorded_h: 34 + 53 / 60,
        entries: [],
        booked_h: 34 + 50 / 60,
        open_h: 0,
        before: null,
      },
    });
    const el = await mount(panelHass(OVERVIEW, week));
    const line = q(el, "[data-booked]")!;
    expect(t(line).trim()).toBe("34:53 h gearbeitet · gebucht 34:50 ✓");
    expect(line.querySelector("[aria-label=vollständig]")).not.toBeNull();
  });
});
