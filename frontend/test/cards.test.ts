import { beforeEach, describe, expect, it, vi } from "vitest";
import "../src/main";
import type { Hass } from "../src/types";
import {
  DETECTION,
  SUMMARY,
  WEEK,
  click,
  fakeHass,
  openSession,
  press,
  saves,
  q,
  qa,
  settle,
  t,
  text,
  type,
} from "./fixtures";
type CardEl = HTMLElement & {
  hass?: Hass;
  setConfig(config: Record<string, unknown>): void;
  updateComplete: Promise<boolean>;
};
async function mount(
  tag: string,
  hass: Hass | undefined,
  config: Record<string, unknown> = {},
) {
  const el = document.createElement(tag) as CardEl;
  el.setConfig({ type: `custom:${tag}`, ...config });
  if (hass) el.hass = hass;
  document.body.appendChild(el);
  await settle(el);
  return el;
}
beforeEach(() => {
  document.body.innerHTML = "";
});
const CARDS = [
  "arbeitszeit-summary",
  "arbeitszeit-week",
  "arbeitszeit-sessions",
  "arbeitszeit-detection",
];
describe("registration", () => {
  it("lists all four cards in the card picker", () => {
    const registered = (
      window as unknown as {
        customCards?: {
          type: string;
          name: string;
        }[];
      }
    ).customCards;
    expect(registered).toBeDefined();
    for (const tag of CARDS) {
      const entry = registered!.find((c) => c.type === tag);
      expect(entry, `${tag} is not in window.customCards`).toBeDefined();
      expect(entry!.name).toMatch(/Arbeitszeit/);
    }
  });
  it.each(CARDS)(
    "%s is defined with a visual editor, a stub config and a size",
    async (tag) => {
      const ctor = customElements.get(tag) as unknown as {
        getConfigElement(): Promise<HTMLElement> | HTMLElement;
        getStubConfig(): Record<string, unknown>;
      };
      expect(ctor, `${tag} is not defined`).toBeDefined();
      expect(ctor.getStubConfig()).toEqual({ type: `custom:${tag}` });
      const editor = await ctor.getConfigElement();
      expect(editor.tagName.toLowerCase()).toBe(`${tag}-editor`);
      const el = (await mount(tag, fakeHass())) as unknown as {
        getCardSize(): number;
      };
      expect(el.getCardSize()).toBeGreaterThan(0);
    },
  );
});
describe.each(CARDS)("%s (shared behaviour)", (tag) => {
  it("does not crash before hass arrives", async () => {
    const el = await mount(tag, undefined);
    expect(q(el, "[data-unavailable]")).not.toBeNull();
  });
  it("says it is not loaded and goes back to the data when it comes back", async () => {
    const failing: Record<string, unknown> = {
      "arbeitszeit/week": {
        code: "not_loaded",
        message: "Arbeitszeit ist nicht geladen.",
      },
      "arbeitszeit/summary": {
        code: "not_loaded",
        message: "Arbeitszeit ist nicht geladen.",
      },
      "arbeitszeit/detection": {
        code: "not_available",
        message: "Erkennung ist nicht eingerichtet.",
      },
    };
    const hass = fakeHass({}, failing);
    const el = await mount(tag, hass);
    expect(t(q(el, "[data-unavailable]"))).toMatch(
      /nicht (geladen|eingerichtet)/,
    );
    for (const key of Object.keys(failing)) delete failing[key];
    hass.changed();
    await settle(el);
    expect(q(el, "[data-unavailable]")).toBeNull();
    expect(q(el, "[data-error]")).toBeNull();
    expect(text(el).length).toBeGreaterThan(20);
  });
  it("shows its configured title", async () => {
    const el = await mount(tag, fakeHass(), { title: "Mein Titel" });
    expect(text(el)).toContain("Mein Titel");
  });
});
describe("arbeitszeit-summary", () => {
  it("shows today, week and balance equal to the data", async () => {
    const hass = fakeHass();
    const el = await mount("arbeitszeit-summary", hass);
    expect(hass.callWS).toHaveBeenCalledWith({ type: "arbeitszeit/summary" });
    expect(t(q(el, "[data-tile=today]"))).toContain("4:00");
    expect(t(q(el, "[data-tile=today]"))).toContain("7:00");
    expect(t(q(el, "[data-tile=today]"))).toContain("−3:00");
    expect(t(q(el, "[data-tile=week]"))).toContain("8:15");
    expect(t(q(el, "[data-tile=week]"))).toContain("35:00");
    expect(t(q(el, "[data-tile=balance]"))).toContain("3:30");
    expect(t(q(el, "[data-tile=balance]"))).toContain("0:30");
  });
  it("shows the delta the integration sent, not one recomputed from rounded figures", async () => {
    const el = await mount(
      "arbeitszeit-summary",
      fakeHass({
        "arbeitszeit/summary": {
          ...SUMMARY,
          today: { worked_h: 4, credit_h: 0, target_h: 7, delta_h: -2.5 },
        },
      }),
    );
    expect(t(q(el, "[data-tile=today]"))).toContain("−2:30");
    expect(t(q(el, "[data-tile=today]"))).not.toContain("−3:00");
  });
  it("shows that a session is running", async () => {
    const el = await mount("arbeitszeit-summary", fakeHass());
    expect(t(q(el, "[data-status]"))).toContain("Arbeitet");
  });
  it("can hide tiles", async () => {
    const el = await mount("arbeitszeit-summary", fakeHass(), {
      show_balance: false,
    });
    expect(q(el, "[data-tile=balance]")).toBeNull();
    expect(q(el, "[data-tile=today]")).not.toBeNull();
  });
});
describe("arbeitszeit-week", () => {
  it("draws one bar per day with the worked share and a target line", async () => {
    const el = await mount("arbeitszeit-week", fakeHass());
    expect(qa(el, "[data-day]")).toHaveLength(7);
    const monday = q(el, "[data-day=2026-12-07]")!;
    const worked = monday.querySelector("[data-worked]");
    expect(worked).not.toBeNull();
    expect(monday.querySelector("[data-target]")).not.toBeNull();
    expect(t(monday)).toContain("4:00");
    const w = (n: Element) =>
      parseFloat(
        (n as HTMLElement).style.height || (n as HTMLElement).style.width,
      );
    const tuesday = q(el, "[data-day=2026-12-08]")!;
    expect(w(tuesday.querySelector("[data-worked]")!)).toBeLessThan(
      w(monday.querySelector("[data-worked]")!),
    );
  });
  it("stacks the Einsatz credit separately, only where there is one", async () => {
    const el = await mount("arbeitszeit-week", fakeHass());
    expect(q(el, "[data-day=2026-12-08] [data-einsatz]")).not.toBeNull();
    expect(q(el, "[data-day=2026-12-07] [data-einsatz]")).toBeNull();
    expect(t(q(el, "[data-day=2026-12-08]"))).toContain("0:45");
  });
  it("shows the week totals and the label", async () => {
    const el = await mount("arbeitszeit-week", fakeHass());
    expect(text(el)).toContain("KW 50");
    expect(text(el)).toContain("8:15");
    expect(text(el)).toContain("35:00");
  });
  it("leaves the Einsatz credit out of the header when show_einsatz is off", async () => {
    const el = await mount("arbeitszeit-week", fakeHass(), {
      show_einsatz: false,
    });
    expect(text(el)).toContain("7:30");
    expect(text(el)).not.toContain("8:15");
  });
  it.each([
    [true, "8:15"],
    [false, "7:30"],
  ] as const)(
    "excludes office hours from the total with show_einsatz=%s",
    async (show_einsatz, total) => {
      const days = WEEK.days.map((d, i) =>
        i === 2 ? { ...d, worked_h: 6, absence: "buerotag" } : d,
      );
      const el = await mount(
        "arbeitszeit-week",
        fakeHass({ "arbeitszeit/week": { ...WEEK, days } }),
        { show_einsatz },
      );
      expect(t(q(el, ".head"))).toContain(total);
      expect(t(q(el, "[data-day=2026-12-09]"))).toContain("6:00");
    },
  );
  it("marks today", async () => {
    const el = await mount("arbeitszeit-week", fakeHass());
    expect(q(el, "[data-day=2026-12-09]")!.classList.contains("today")).toBe(
      true,
    );
  });
});
describe("arbeitszeit-sessions", () => {
  it("shows all seven days and opens today", async () => {
    const el = await mount("arbeitszeit-sessions", fakeHass());
    expect(qa(el, "[data-day]")).toHaveLength(7);
    expect(
      qa(el, '[data-day][aria-expanded="true"]').map((n) => n.dataset.day),
    ).toEqual(["2026-12-09"]);
  });
  it("shows the sessions of a tapped day with times, kind and note", async () => {
    const el = await mount("arbeitszeit-sessions", fakeHass());
    await press(el, '[data-day="2026-12-08"]');
    expect(qa(el, "[data-session]")).toHaveLength(2);
    expect(t(q(el, "[data-session=s2]"))).toContain("08:30–12:00");
    expect(t(q(el, "[data-session=s2]"))).toContain("Plan");
    expect(t(q(el, "[data-session=s3]"))).toContain("Einsatz");
  });
  it("hides breaks when show_breaks is off", async () => {
    const week = structuredClone(WEEK);
    Object.assign(week.days[0], {
      blocks: [
        {
          session_id: "s1",
          kind: "work",
          confirmed: true,
          date: "2026-12-07",
          start_time: "08:00",
          from: 480,
          to: 720,
          gaps: [{ break_id: "b1", from: 600, to: 630 }],
        },
      ],
    });
    const el = await mount(
      "arbeitszeit-sessions",
      fakeHass({ "arbeitszeit/week": week }),
      { show_breaks: false },
    );
    await openSession(el, "2026-12-07", "s1");
    expect(q(el, "[data-gap]")).toBeNull();
    expect(q(el, "[data-action=deduct-break]")).toBeNull();
    expect(t(q(el, "[data-session=s1]"))).not.toContain("Pause");
  });
  it("shows breaks when show_breaks is on", async () => {
    const el = await mount("arbeitszeit-sessions", fakeHass());
    await openSession(el, "2026-12-07", "s1");
    expect(t(q(el, "[data-session=s1]"))).toContain("1 Pause");
    expect(q(el, "[data-action=deduct-break]")).not.toBeNull();
  });
  it("saves through the integration with exact times", async () => {
    const hass = fakeHass();
    const el = await mount("arbeitszeit-sessions", hass);
    await openSession(el, "2026-12-07", "s1");
    type(el, "start", "8h");
    await press(el, "[data-action=save]");
    expect(saves(hass)).toEqual([]);
    expect(q(el, "[data-error]")).not.toBeNull();
    type(el, "start", "815");
    await press(el, "[data-action=save]");
    expect(saves(hass)).toEqual([
      { session_id: "s1", start: "2026-12-07 08:15:00" },
    ]);
    expect(q(el, "[data-editor]")).toBeNull();
  });
  it("deletes only after a confirmation and reloads the week", async () => {
    const hass = fakeHass();
    const el = await mount("arbeitszeit-sessions", hass);
    await openSession(el, "2026-12-08", "s2");
    const before = hass.callWS.mock.calls.length;
    await press(el, "[data-action=delete]");
    expect(hass.callService).not.toHaveBeenCalled();
    await press(el, "[data-action=confirm-delete]");
    expect(hass.callService).toHaveBeenCalledWith(
      "arbeitszeit",
      "delete_session",
      { session_id: "s2" },
    );
    expect(hass.callWS.mock.calls.length).toBeGreaterThan(before);
  });
});
describe("arbeitszeit-detection", () => {
  it("shows the verdict, the reasons and the signals", async () => {
    const hass = fakeHass();
    const el = await mount("arbeitszeit-detection", hass);
    expect(hass.callWS).toHaveBeenCalledWith({ type: "arbeitszeit/detection" });
    expect(t(q(el, "[data-verdict]"))).toContain("Arbeit");
    expect(text(el)).toContain("Laptop in Benutzung");
    expect(text(el)).toContain("Anwesend am Schreibtisch");
    expect(t(q(el, "[data-signal=at_desk]"))).toMatch(/Ja/);
    expect(t(q(el, "[data-signal=pc_active]"))).toMatch(/Nein/);
    expect(t(q(el, "[data-signal=start_ok]"))).toMatch(/Unbekannt/);
    expect(text(el)).toContain("160");
  });
  it("calls a start that only the re-arm rule blocks paused", async () => {
    const el = await mount(
      "arbeitszeit-detection",
      fakeHass({
        "arbeitszeit/detection": {
          ...DETECTION,
          signals: { ...DETECTION.signals, start_ok: true },
          paused: true,
        },
      }),
    );
    expect(t(q(el, "[data-signal=start_ok]"))).toContain("Pausiert");
    expect(t(q(el, "[data-signal=start_ok]"))).not.toContain("Ja");
  });
  it("shows an allowed start as yes while not paused", async () => {
    const el = await mount(
      "arbeitszeit-detection",
      fakeHass({
        "arbeitszeit/detection": {
          ...DETECTION,
          signals: { ...DETECTION.signals, start_ok: true },
        },
      }),
    );
    expect(t(q(el, "[data-signal=start_ok]"))).toContain("Ja");
  });
  it("can hide the signals", async () => {
    const el = await mount("arbeitszeit-detection", fakeHass(), {
      show_signals: false,
    });
    expect(q(el, "[data-signal=at_desk]")).toBeNull();
    expect(q(el, "[data-verdict]")).not.toBeNull();
  });
});
describe("the editors", () => {
  const EDITORS: [string, string, "checkbox" | "text", unknown][] = [
    ...CARDS.map((tag): [string, string, "text", unknown] => [
      tag,
      "title",
      "text",
      "Neu",
    ]),
    ["arbeitszeit-summary", "show_balance", "checkbox", false],
    ["arbeitszeit-week", "show_einsatz", "checkbox", false],
    ["arbeitszeit-sessions", "show_breaks", "checkbox", false],
    ["arbeitszeit-detection", "show_signals", "checkbox", false],
  ];
  it.each(EDITORS)("%s: %s is editable", async (tag, name, kind, value) => {
    const ctor = customElements.get(tag) as unknown as {
      getConfigElement(): Promise<CardEl> | CardEl;
    };
    const editor = await ctor.getConfigElement();
    editor.setConfig({ type: `custom:${tag}` });
    document.body.appendChild(editor);
    await settle(editor);
    const seen = vi.fn();
    editor.addEventListener("config-changed", (e) =>
      seen((e as CustomEvent).detail.config),
    );
    if (kind === "text") type(editor, name, value as string);
    else {
      const box = q(editor, `[data-field=${name}]`) as HTMLInputElement | null;
      expect(box, `no switch ${name}`).not.toBeNull();
      box!.checked = value as boolean;
      box!.dispatchEvent(new Event("change"));
    }
    expect(seen).toHaveBeenCalledWith({ type: `custom:${tag}`, [name]: value });
  });
});
describe("service errors in German", () => {
  const KEY = "component.arbeitszeit.exceptions.end_before_start.message";
  const failure = {
    code: "service_validation_error",
    message: "Validation error: End is before start",
    translation_domain: "arbeitszeit",
    translation_key: "end_before_start",
    translation_placeholders: {},
  };
  function germanHass() {
    const hass = fakeHass({}, {}, { [KEY]: "Ende liegt vor Beginn" });
    Object.assign(hass, { config: { time_zone: "Europe/Berlin" } });
    return { hass, loadBackendTranslation: hass.loadBackendTranslation };
  }
  it.each([
    [{}, "Ende liegt vor Beginn"],
    [
      { translation_key: "unknown_key", message: "Etwas ging schief" },
      "Etwas ging schief",
    ],
    [
      { translation_key: undefined, message: "Ende liegt vor Beginn" },
      "Ende liegt vor Beginn",
    ],
  ])(
    "shows the translated text of a refused edit, else its message",
    async (over, shown) => {
      const { hass, loadBackendTranslation } = germanHass();
      const answer = hass.callWS.getMockImplementation() as (
        msg: Record<string, unknown>,
      ) => Promise<unknown>;
      hass.callWS.mockImplementation(async (msg) => {
        if (msg.type === "arbeitszeit/save_session")
          throw { ...failure, ...over };
        return answer(msg);
      });
      const el = await mount("arbeitszeit-sessions", hass);
      expect(loadBackendTranslation).toHaveBeenCalledWith(
        "exceptions",
        "arbeitszeit",
      );
      await openSession(el, "2026-12-07", "s1");
      type(el, "end", "07:00");
      click(el, "[data-action=save]");
      await settle(el);
      expect(t(q(el, "[data-error]"))).toContain(shown);
      expect(t(q(el, "[data-error]"))).not.toContain("Validation error");
      expect(q(el, "[data-action=save]")).not.toBeNull();
    },
  );
});
describe("live refresh", () => {
  it.each([
    ["arbeitszeit-summary", "arbeitszeit/summary"],
    ["arbeitszeit-sessions", "arbeitszeit/week"],
  ])("%s reloads when the integration reports a change", async (tag, type) => {
    const hass = fakeHass();
    const el = await mount(tag, hass);
    expect(hass.subscribeMessage).toHaveBeenCalledWith(expect.any(Function), {
      type: "arbeitszeit/subscribe",
    });
    hass.callWS.mockClear();
    hass.changed();
    await settle(el);
    expect(hass.callWS).toHaveBeenCalledWith(expect.objectContaining({ type }));
  });
  it("stops listening when the card goes away and subscribes again when it returns", async () => {
    const hass = fakeHass();
    const el = await mount("arbeitszeit-week", hass);
    el.remove();
    await settle(el);
    expect(hass.unsubscribe).toHaveBeenCalledTimes(1);
    document.body.appendChild(el);
    await settle(el);
    expect(hass.subscribeMessage).toHaveBeenCalledTimes(2);
  });
  it("still shows the data when the subscription fails", async () => {
    const hass = fakeHass();
    hass.subscribeMessage.mockRejectedValueOnce(new Error("no"));
    const el = await mount("arbeitszeit-summary", hass);
    expect(q(el, "[data-tile=today]")).not.toBeNull();
    expect(q(el, "[data-unavailable]")).toBeNull();
  });
  it("reloads under an open editor and keeps what is being typed", async () => {
    const hass = fakeHass();
    const el = await mount("arbeitszeit-sessions", hass);
    await openSession(el, "2026-12-07", "s1");
    type(el, "end", "11:30");
    hass.callWS.mockClear();
    hass.changed();
    await settle(el);
    expect(hass.callWS).toHaveBeenCalled();
    expect((q(el, "[data-field=end]") as HTMLInputElement).value).toBe("11:30");
  });
});
describe("a failed reload in the sessions card", () => {
  it("keeps the view and what is typed, with the error above", async () => {
    const hass = fakeHass();
    const el = await mount("arbeitszeit-sessions", hass);
    await openSession(el, "2026-12-07", "s1");
    type(el, "note", "halb");
    hass.callWS.mockRejectedValue({ message: "Verbindung weg" });
    hass.changed();
    await settle(el);
    expect(q(el, "[data-unavailable]")).toBeNull();
    expect(t(q(el, "[data-error]"))).toContain("Verbindung weg");
    expect((q(el, "[data-field=note]") as HTMLInputElement).value).toBe("halb");
  });
});
