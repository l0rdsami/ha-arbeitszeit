import { beforeEach, describe, expect, it, vi } from "vitest";
import "../src/main";
import type { DetectionData, Hass, SummaryData, WeekData } from "../src/types";

// Synthetic data only.
const SUMMARY: SummaryData = {
  status: "arbeitet",
  running_since: "2026-12-09T07:30:00+00:00",
  today: { worked_h: 4, credit_h: 0, target_h: 7, delta_h: -3 },
  week: { worked_h: 7.5, credit_h: 0.75, target_h: 35, delta_h: -26.75 },
  balance_h: 3.5,
  balance_incl_today_h: 0.5,
};

const DETECTION: DetectionData = {
  verdict: "arbeit",
  mode: "shadow",
  reasons: ["Laptop in Benutzung", "Anwesend am Schreibtisch"],
  signals: {
    at_desk: true,
    laptop_online: true,
    laptop_in_use: true,
    pc_active: false,
    start_ok: null,
  },
  power_w: 160,
  baseline_w: 41,
};

const day = (i: number, over: Record<string, unknown> = {}) => ({
  date: `2026-12-${String(7 + i).padStart(2, "0")}`,
  target_h: i < 5 ? 7 : 0,
  worked_h: 0,
  einsatz_credit_h: 0,
  booked_h: null,
  diff_h: null,
  absence: null,
  sessions: [],
  ...over,
});

const session = (id: string, over: Record<string, unknown> = {}) => ({
  id,
  kind: "work" as const,
  date: "2026-12-07",
  start_time: "08:00",
  end_time: "12:00",
  note: "",
  source: "manual",
  running: false,
  breaks: [],
  ...over,
});

const WEEK: WeekData = {
  week_start: "2026-12-07",
  week_end: "2026-12-13",
  today: "2026-12-09",
  totals: { worked_h: 7.5, credit_h: 0.75, target_h: 35, delta_h: -26.75 },
  days: [
    day(0, {
      worked_h: 4,
      sessions: [session("s1")],
    }),
    day(1, {
      worked_h: 3.5,
      einsatz_credit_h: 0.75,
      sessions: [
        session("s2", {
          date: "2026-12-08",
          start_time: "08:30",
          end_time: "12:00",
          note: "Plan",
        }),
        session("s3", {
          date: "2026-12-08",
          kind: "einsatz",
          start_time: "19:00",
          end_time: "19:45",
        }),
      ],
    }),
    day(2),
    day(3),
    day(4),
    day(5),
    day(6),
  ],
  open_reviews: [
    {
      id: "r1",
      start: "2026-12-07T07:02:00+00:00",
      end: "2026-12-07T11:00:00+00:00",
      text: "Erkannt 08:02-12:00",
      date: "2026-12-07",
      start_time: "08:02",
      end_date: "2026-12-07",
      end_time: "12:00",
    },
  ],
  pending_breaks: [
    {
      id: "b1",
      session_id: "s1",
      date: "2026-12-07",
      start_time: "10:00",
      end_time: "10:30",
    },
  ],
  detection_mode: "shadow",
  forms: {
    erkennung_korrigieren: "script.fix",
    sitzung_nachtragen: "script.x",
  },
};
const EMPTY_WEEK: WeekData = {
  ...WEEK,
  days: [0, 1, 2, 3, 4, 5, 6].map((i) => day(i)),
  open_reviews: [],
  pending_breaks: [],
};

type FakeHass = Hass & {
  callWS: ReturnType<typeof vi.fn>;
  callService: ReturnType<typeof vi.fn>;
  subscribeMessage: ReturnType<typeof vi.fn>;
  unsubscribe: ReturnType<typeof vi.fn>;
  changed(): void;
};

function fakeHass(
  answers: Record<string, unknown> = {},
  failing: Record<string, unknown> = {},
): FakeHass {
  const data: Record<string, unknown> = {
    "arbeitszeit/week": WEEK,
    "arbeitszeit/summary": SUMMARY,
    "arbeitszeit/detection": DETECTION,
    ...answers,
  };
  const callWS = vi.fn(async (msg: Record<string, unknown>) => {
    const type = msg.type as string;
    if (type in failing) throw failing[type];
    return structuredClone(data[type] ?? {});
  });
  const callService = vi.fn(async () => ({}));
  const unsubscribe = vi.fn();
  let push: (message: unknown) => void = () => {};
  const subscribeMessage = vi.fn(
    async (callback: (message: unknown) => void) => {
      push = callback;
      return unsubscribe;
    },
  );
  return {
    callWS,
    callService,
    connection: { subscribeMessage },
    changed: () => push({}),
    unsubscribe,
    subscribeMessage,
  } as unknown as FakeHass;
}

type CardEl = HTMLElement & {
  hass?: Hass;
  setConfig(config: Record<string, unknown>): void;
  updateComplete: Promise<boolean>;
};

async function settle(el: { updateComplete: Promise<boolean> }) {
  for (let i = 0; i < 5; i++) {
    await new Promise((r) => setTimeout(r, 0));
    await el.updateComplete;
  }
}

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

const text = (el: HTMLElement) =>
  el.shadowRoot!.textContent!.replace(/\s+/g, " ");
/** Text of an element inside a card's shadow root. */
const t = (node: Element | null) => {
  expect(node, "element not found").not.toBeNull();
  return node!.textContent!.replace(/\s+/g, " ");
};
const q = (el: HTMLElement, selector: string) =>
  el.shadowRoot!.querySelector(selector) as HTMLElement | null;
const qa = (el: HTMLElement, selector: string) =>
  [...el.shadowRoot!.querySelectorAll(selector)] as HTMLElement[];
function click(el: HTMLElement, selector: string) {
  const node = q(el, selector);
  expect(node, `nothing matches ${selector}`).not.toBeNull();
  node!.click();
}
function type(el: HTMLElement, name: string, value: string) {
  const node = q(el, `[data-field=${name}]`) as HTMLInputElement | null;
  expect(node, `no field ${name}`).not.toBeNull();
  node!.value = value;
  node!.dispatchEvent(new Event("input"));
}

beforeEach(() => {
  document.body.innerHTML = "";
});

const CARDS = [
  "arbeitszeit-summary",
  "arbeitszeit-week",
  "arbeitszeit-sessions",
  "arbeitszeit-reviews",
  "arbeitszeit-detection",
];

describe("registration", () => {
  it("lists all five cards in the card picker", () => {
    const registered = (
      window as unknown as { customCards?: { type: string; name: string }[] }
    ).customCards;
    expect(registered).toBeDefined();
    for (const tag of CARDS) {
      const entry = registered!.find((c) => c.type === tag);
      expect(entry, `${tag} is not in window.customCards`).toBeDefined();
      expect(entry!.name).toMatch(/Arbeitszeit/);
    }
  });

  it.each(CARDS)(
    "%s is defined with a visual editor and a stub config",
    async (tag) => {
      const ctor = customElements.get(tag) as unknown as {
        getConfigElement(): Promise<HTMLElement> | HTMLElement;
        getStubConfig(): Record<string, unknown>;
      };
      expect(ctor, `${tag} is not defined`).toBeDefined();
      expect(ctor.getStubConfig()).toEqual({ type: `custom:${tag}` });
      const editor = await ctor.getConfigElement();
      expect(editor.tagName.toLowerCase()).toBe(`${tag}-editor`);
    },
  );

  it.each(CARDS)("%s reports a card size", async (tag) => {
    const el = await mount(tag, fakeHass());
    expect(
      (el as unknown as { getCardSize(): number }).getCardSize(),
    ).toBeGreaterThan(0);
  });
});

describe.each(CARDS)("%s (shared behaviour)", (tag) => {
  it("shows a clear message while the integration is not loaded", async () => {
    const hass = fakeHass(
      {},
      {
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
      },
    );
    const el = await mount(tag, hass);

    const shown = q(el, "[data-unavailable]");
    expect(shown, "no unavailable message").not.toBeNull();
    expect(shown!.textContent).toMatch(/nicht (geladen|eingerichtet)/);
  });

  it("does not crash before hass arrives", async () => {
    const el = await mount(tag, undefined);

    expect(q(el, "[data-unavailable]")).not.toBeNull();
  });

  it("goes back to the data when the integration comes back", async () => {
    const notLoaded = {
      code: "not_loaded",
      message: "Arbeitszeit ist nicht geladen.",
    };
    const failing: Record<string, unknown> = {
      "arbeitszeit/week": notLoaded,
      "arbeitszeit/summary": notLoaded,
      "arbeitszeit/detection": notLoaded,
    };
    const hass = fakeHass({}, failing);
    const el = await mount(tag, hass);
    expect(q(el, "[data-unavailable]")).not.toBeNull();

    for (const key of Object.keys(failing)) delete failing[key];
    hass.changed();
    await settle(el);

    expect(q(el, "[data-unavailable]")).toBeNull();
    expect(text(el)).not.toContain("nicht geladen");
    expect(el.shadowRoot!.querySelector("[data-error]")).toBeNull();
    expect(text(el).length).toBeGreaterThan(20);
  });

  it("uses a container query so it fits a phone-width column", () => {
    const ctor = customElements.get(tag) as unknown as {
      styles: { cssText: string } | { cssText: string }[];
    };
    const css = ([] as { cssText: string }[])
      .concat(ctor.styles)
      .map((s) => s.cssText)
      .join("");
    expect(css).toContain("@container");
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
    expect(t(q(el, "[data-tile=today]"))).toContain("7:00"); // Soll
    expect(t(q(el, "[data-tile=today]"))).toContain("−3:00");
    expect(t(q(el, "[data-tile=week]"))).toContain("8:15"); // worked + credit
    expect(t(q(el, "[data-tile=week]"))).toContain("35:00");
    expect(t(q(el, "[data-tile=balance]"))).toContain("3:30");
    expect(t(q(el, "[data-tile=balance]"))).toContain("0:30"); // incl. today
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
    ); // 3.5 h < 4 h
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

  it("marks today", async () => {
    const el = await mount("arbeitszeit-week", fakeHass());

    expect(q(el, "[data-day=2026-12-09]")!.classList.contains("today")).toBe(
      true,
    );
  });
});

describe("arbeitszeit-sessions", () => {
  it("lists the sessions of the week with times, kind and note", async () => {
    const el = await mount("arbeitszeit-sessions", fakeHass());

    expect(qa(el, "[data-session]")).toHaveLength(3);
    expect(t(q(el, "[data-session=s2]"))).toContain("08:30");
    expect(t(q(el, "[data-session=s2]"))).toContain("Plan");
    expect(t(q(el, "[data-session=s3]"))).toContain("Einsatz");
  });

  it("says so when there are none", async () => {
    const el = await mount(
      "arbeitszeit-sessions",
      fakeHass({ "arbeitszeit/week": EMPTY_WEEK }),
    );

    expect(text(el)).toContain("Keine Sitzungen");
  });

  it("edits through arbeitszeit.edit_session with exact times", async () => {
    const hass = fakeHass();
    const el = await mount("arbeitszeit-sessions", hass);

    click(el, "[data-session=s1] [data-action=edit]");
    await settle(el);
    type(el, "start", "08:15");
    click(el, "[data-action=save]");
    await settle(el);

    expect(hass.callService).toHaveBeenCalledWith(
      "arbeitszeit",
      "edit_session",
      {
        session_id: "s1",
        start: "2026-12-07 08:15:00",
      },
    );
  });

  it("shows the validation error of the service inline and keeps editing", async () => {
    const hass = fakeHass();
    hass.callService.mockRejectedValueOnce({
      message: "Ende liegt vor Beginn",
    });
    const el = await mount("arbeitszeit-sessions", hass);

    click(el, "[data-session=s1] [data-action=edit]");
    await settle(el);
    type(el, "end", "07:00");
    click(el, "[data-action=save]");
    await settle(el);

    expect(t(q(el, "[data-error]"))).toContain("Ende liegt vor Beginn");
    expect(q(el, "[data-action=save]")).not.toBeNull();
  });

  it("rejects a malformed time without calling the service", async () => {
    const hass = fakeHass();
    const el = await mount("arbeitszeit-sessions", hass);

    click(el, "[data-session=s1] [data-action=edit]");
    await settle(el);
    type(el, "start", "8h");
    click(el, "[data-action=save]");
    await settle(el);

    expect(hass.callService).not.toHaveBeenCalled();
    expect(q(el, "[data-error]")).not.toBeNull();
  });

  it("deletes only after a confirmation, through arbeitszeit.delete_session", async () => {
    const hass = fakeHass();
    const el = await mount("arbeitszeit-sessions", hass);

    click(el, "[data-session=s2] [data-action=delete]");
    await settle(el);
    expect(hass.callService).not.toHaveBeenCalled();
    click(el, "[data-action=confirm-delete]");
    await settle(el);

    expect(hass.callService).toHaveBeenCalledWith(
      "arbeitszeit",
      "delete_session",
      {
        session_id: "s2",
      },
    );
  });

  it("reloads the week after a change", async () => {
    const hass = fakeHass();
    const el = await mount("arbeitszeit-sessions", hass);
    const before = hass.callWS.mock.calls.length;

    click(el, "[data-session=s2] [data-action=delete]");
    await settle(el);
    click(el, "[data-action=confirm-delete]");
    await settle(el);

    expect(hass.callWS.mock.calls.length).toBeGreaterThan(before);
  });
});

describe("arbeitszeit-reviews", () => {
  it("lists open shadow reviews and break questions", async () => {
    const el = await mount("arbeitszeit-reviews", fakeHass());

    expect(t(q(el, "[data-review=r1]"))).toContain("Erkannt 08:02-12:00");
    expect(t(q(el, "[data-break=b1]"))).toContain("10:00–10:30");
  });

  it.each([
    ["confirm", "confirm"],
    ["reject", "reject"],
  ])("%s calls review_shadow like the panel", async (action, decision) => {
    const hass = fakeHass();
    const el = await mount("arbeitszeit-reviews", hass);

    click(el, `[data-review=r1] [data-action=${action}]`);
    await settle(el);

    expect(hass.callService).toHaveBeenCalledWith(
      "arbeitszeit",
      "review_shadow",
      {
        session_id: "r1",
        decision,
      },
    );
  });

  it.each([
    ["deduct", true],
    ["keep", false],
  ])(
    "answers a break question (%s) through answer_break",
    async (action, deduct) => {
      const hass = fakeHass();
      const el = await mount("arbeitszeit-reviews", hass);

      click(el, `[data-break=b1] [data-action=${action}]`);
      await settle(el);

      expect(hass.callWS).toHaveBeenCalledWith({
        type: "arbeitszeit/answer_break",
        break_id: "b1",
        deduct,
      });
    },
  );

  it("shows a refused answer inline", async () => {
    const hass = fakeHass(
      {},
      {
        "arbeitszeit/answer_break": {
          message: "Diese Frage ist nicht mehr offen.",
        },
      },
    );
    const el = await mount("arbeitszeit-reviews", hass);

    click(el, "[data-break=b1] [data-action=keep]");
    await settle(el);

    expect(t(q(el, "[data-error]"))).toContain("nicht mehr offen");
  });

  it("says that nothing is open", async () => {
    const el = await mount(
      "arbeitszeit-reviews",
      fakeHass({ "arbeitszeit/week": EMPTY_WEEK }),
    );

    expect(text(el)).toContain("Keine offenen Fragen");
  });

  it("can hide itself when nothing is open", async () => {
    const el = await mount(
      "arbeitszeit-reviews",
      fakeHass({ "arbeitszeit/week": EMPTY_WEEK }),
      { hide_when_empty: true },
    );

    expect(text(el)).not.toContain("Keine offenen Fragen");
    expect(el.hasAttribute("hidden") || el.style.display === "none").toBe(true);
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

  it("can hide the signals", async () => {
    const el = await mount("arbeitszeit-detection", fakeHass(), {
      show_signals: false,
    });

    expect(q(el, "[data-signal=at_desk]")).toBeNull();
    expect(q(el, "[data-verdict]")).not.toBeNull();
  });
});

describe("the editors", () => {
  const EDITORS: [string, string, "checkbox" | "text", string, unknown][] = [
    ["arbeitszeit-summary", "show_balance", "checkbox", "", false],
    ["arbeitszeit-week", "show_einsatz", "checkbox", "", false],
    ["arbeitszeit-sessions", "show_breaks", "checkbox", "", false],
    ["arbeitszeit-reviews", "hide_when_empty", "checkbox", "", true],
    ["arbeitszeit-detection", "show_signals", "checkbox", "", false],
  ];

  it.each(CARDS)("%s: the title is editable", async (tag) => {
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

    type(editor, "title", "Neu");

    expect(seen).toHaveBeenCalledWith({ type: `custom:${tag}`, title: "Neu" });
  });

  it.each(EDITORS)(
    "%s: %s is a switch",
    async (tag, name, _kind, _v, expected) => {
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

      const box = q(editor, `[data-field=${name}]`) as HTMLInputElement | null;
      expect(box, `no switch ${name}`).not.toBeNull();
      box!.checked = expected as boolean;
      box!.dispatchEvent(new Event("change"));

      expect(seen).toHaveBeenCalledWith({
        type: `custom:${tag}`,
        [name]: expected,
      });
    },
  );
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
    const hass = fakeHass();
    const localize = vi.fn((key: string) =>
      key === KEY ? "Ende liegt vor Beginn" : "",
    );
    const loadBackendTranslation = vi.fn(async () => localize);
    Object.assign(hass, {
      localize,
      loadBackendTranslation,
      config: { time_zone: "Europe/Berlin" },
    });
    return { hass, localize, loadBackendTranslation };
  }

  it("loads the integration's exception texts", async () => {
    const { hass, loadBackendTranslation } = germanHass();
    await mount("arbeitszeit-sessions", hass);

    expect(loadBackendTranslation).toHaveBeenCalledWith(
      "exceptions",
      "arbeitszeit",
    );
  });

  it("shows the translated text of a refused edit, not the English one", async () => {
    const { hass } = germanHass();
    hass.callService.mockRejectedValueOnce(failure);
    const el = await mount("arbeitszeit-sessions", hass);

    click(el, "[data-session=s1] [data-action=edit]");
    await settle(el);
    type(el, "end", "07:00");
    click(el, "[data-action=save]");
    await settle(el);

    expect(t(q(el, "[data-error]"))).toContain("Ende liegt vor Beginn");
    expect(t(q(el, "[data-error]"))).not.toContain("Validation error");
  });

  it("shows the translated text of a refused review answer", async () => {
    const { hass } = germanHass();
    hass.callService.mockRejectedValueOnce(failure);
    const el = await mount("arbeitszeit-reviews", hass);

    click(el, "[data-review=r1] [data-action=confirm]");
    await settle(el);

    expect(t(q(el, "[data-error]"))).toContain("Ende liegt vor Beginn");
  });

  it("falls back to the message when there is no translation", async () => {
    const { hass } = germanHass();
    hass.callService.mockRejectedValueOnce({
      ...failure,
      translation_key: "unknown_key",
      message: "Etwas ging schief",
    });
    const el = await mount("arbeitszeit-reviews", hass);

    click(el, "[data-review=r1] [data-action=reject]");
    await settle(el);

    expect(t(q(el, "[data-error]"))).toContain("Etwas ging schief");
  });
});

describe("Korrigieren inline in the reviews card", () => {
  function berlin() {
    const hass = fakeHass();
    Object.assign(hass, { config: { time_zone: "Europe/Berlin" } });
    return hass;
  }

  it("shows time fields prefilled with the detected local times", async () => {
    const el = await mount("arbeitszeit-reviews", berlin());

    click(el, "[data-review=r1] [data-action=correct]");
    await settle(el);

    expect((q(el, "[data-field=start]") as HTMLInputElement).value).toBe(
      "08:02",
    );
    expect((q(el, "[data-field=end]") as HTMLInputElement).value).toBe("12:00");
  });

  it("calls review_shadow with decision correct and the exact new times", async () => {
    const hass = berlin();
    const el = await mount("arbeitszeit-reviews", hass);

    click(el, "[data-review=r1] [data-action=correct]");
    await settle(el);
    type(el, "end", "11:30");
    click(el, "[data-action=save-correction]");
    await settle(el);

    expect(hass.callService).toHaveBeenCalledWith(
      "arbeitszeit",
      "review_shadow",
      {
        session_id: "r1",
        decision: "correct",
        start: "2026-12-07 08:02:00",
        end: "2026-12-07 11:30:00",
      },
    );
  });

  it("rejects a malformed time without calling the service", async () => {
    const hass = berlin();
    const el = await mount("arbeitszeit-reviews", hass);

    click(el, "[data-review=r1] [data-action=correct]");
    await settle(el);
    type(el, "start", "8h");
    click(el, "[data-action=save-correction]");
    await settle(el);

    expect(hass.callService).not.toHaveBeenCalled();
    expect(q(el, "[data-error]")).not.toBeNull();
  });

  it("keeps the end on the next day for a session across midnight", async () => {
    const hass = berlin();
    const overnight = {
      ...WEEK,
      open_reviews: [
        {
          id: "r2",
          start: "2026-12-07T21:00:00+00:00", // 22:00 local
          end: "2026-12-07T23:30:00+00:00", // 00:30 local, next day
          text: "Erkannt 22:00-00:30",
          date: "2026-12-07",
          start_time: "22:00",
          end_date: "2026-12-08",
          end_time: "00:30",
        },
      ],
      pending_breaks: [],
    };
    Object.assign(hass, {
      callWS: vi.fn(async () => structuredClone(overnight)),
    });
    const el = await mount("arbeitszeit-reviews", hass);

    click(el, "[data-review=r2] [data-action=correct]");
    await settle(el);
    type(el, "end", "01:00");
    click(el, "[data-action=save-correction]");
    await settle(el);

    expect(hass.callService).toHaveBeenCalledWith(
      "arbeitszeit",
      "review_shadow",
      {
        session_id: "r2",
        decision: "correct",
        start: "2026-12-07 22:00:00",
        end: "2026-12-08 01:00:00",
      },
    );
  });

  it("can be cancelled", async () => {
    const hass = berlin();
    const el = await mount("arbeitszeit-reviews", hass);

    click(el, "[data-review=r1] [data-action=correct]");
    await settle(el);
    click(el, "[data-action=cancel-correction]");
    await settle(el);

    expect(q(el, "[data-field=start]")).toBeNull();
    expect(hass.callService).not.toHaveBeenCalled();
  });
});

describe("live refresh", () => {
  it.each([
    ["arbeitszeit-summary", "arbeitszeit/summary"],
    ["arbeitszeit-reviews", "arbeitszeit/week"],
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

  it("stops listening when the card goes away", async () => {
    const hass = fakeHass();
    const el = await mount("arbeitszeit-week", hass);

    el.remove();
    await settle(el);

    expect(hass.unsubscribe).toHaveBeenCalledTimes(1);
  });

  it("subscribes again when a card is moved and attached anew", async () => {
    const hass = fakeHass();
    const el = await mount("arbeitszeit-week", hass);
    el.remove();
    await settle(el);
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

  it("does not reload under an open correction form", async () => {
    const hass = fakeHass();
    const el = await mount("arbeitszeit-reviews", hass);
    click(el, "[data-review=r1] [data-action=correct]");
    await settle(el);
    type(el, "end", "11:30");
    hass.callWS.mockClear();

    hass.changed();
    await settle(el);

    expect(hass.callWS).not.toHaveBeenCalled();
    expect((q(el, "[data-field=end]") as HTMLInputElement).value).toBe("11:30");
  });
});
