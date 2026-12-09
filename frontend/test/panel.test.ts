import { beforeEach, describe, expect, it, vi } from "vitest";
import "../src/main";
import type { Hass, WeekData } from "../src/types";

const WEEK: WeekData = {
  week_start: "2026-12-07",
  week_end: "2026-12-13",
  today: "2026-12-09",
  totals: { worked_h: 7.5, credit_h: 0, target_h: 35, delta_h: -27.5 },
  days: [
    {
      date: "2026-12-07",
      target_h: 7,
      worked_h: 4,
      einsatz_credit_h: 0,
      booked_h: null,
      diff_h: null,
      absence: null,
      sessions: [
        {
          id: "s1",
          kind: "work",
          date: "2026-12-07",
          start_time: "08:00",
          end_date: "2026-12-07",
          end_time: "12:00",
          note: "",
          source: "manual",
          running: false,
          breaks: [],
        },
      ],
    },
    ...[1, 2, 3, 4, 5, 6].map((i) => ({
      date: `2026-12-${String(7 + i).padStart(2, "0")}`,
      target_h: i < 5 ? 7 : 0,
      worked_h: 0,
      einsatz_credit_h: 0,
      booked_h: null,
      diff_h: null,
      absence: null,
      sessions: [],
    })),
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
  forms: { sitzung_nachtragen: "script.late" },
};

// what HA's frontend would answer for the integration's backend translations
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

function fakeHass(week: WeekData = WEEK) {
  const callWS = vi.fn(async (msg: Record<string, unknown>) => {
    if (msg.type === "arbeitszeit/week") return structuredClone(week);
    return {};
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
  const localize = vi.fn((key: string) => GERMAN[key] ?? "");
  const loadBackendTranslation = vi.fn(async () => localize);
  return {
    callWS,
    callService,
    localize,
    loadBackendTranslation,
    connection: { subscribeMessage },
    // test handles
    changed: () => push({}),
    unsubscribe,
    subscribeMessage,
  } as unknown as Hass & {
    callWS: typeof callWS;
    callService: typeof callService;
    loadBackendTranslation: typeof loadBackendTranslation;
    changed: () => void;
    unsubscribe: typeof unsubscribe;
    subscribeMessage: typeof subscribeMessage;
  };
}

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

async function settle(el: { updateComplete: Promise<boolean> }) {
  for (let i = 0; i < 5; i++) {
    await new Promise((r) => setTimeout(r, 0));
    await el.updateComplete;
  }
}

const text = (el: HTMLElement) =>
  el.shadowRoot!.textContent!.replace(/\s+/g, " ");
function click(el: HTMLElement, selector: string) {
  const node = el.shadowRoot!.querySelector(selector) as HTMLElement | null;
  expect(node, `nothing matches ${selector}`).not.toBeNull();
  node!.click();
}
function field(el: HTMLElement, name: string): HTMLInputElement {
  const node = el.shadowRoot!.querySelector(`[data-field=${name}]`);
  expect(node, `no field ${name}`).not.toBeNull();
  return node as HTMLInputElement;
}
function errorText(el: HTMLElement): string {
  const node = el.shadowRoot!.querySelector("[data-error]");
  expect(node, "no error shown").not.toBeNull();
  return node!.textContent ?? "";
}

beforeEach(() => {
  document.body.innerHTML = "";
});

describe("the panel", () => {
  it("asks for the current week and shows its days with times and Soll/Ist", async () => {
    const hass = fakeHass();
    const el = await mount(hass);

    expect(hass.callWS).toHaveBeenCalledWith({ type: "arbeitszeit/week" });
    const shown = text(el);
    expect(shown).toContain("KW 50");
    expect(shown).toContain("08:00");
    expect(shown).toContain("12:00");
    expect(shown).toContain("4:00"); // Ist of Monday
    expect(shown).toContain("7:00"); // Soll
  });

  it("navigates to the previous week", async () => {
    const hass = fakeHass();
    const el = await mount(hass);

    click(el, "[data-action=prev-week]");
    await settle(el);

    expect(hass.callWS).toHaveBeenLastCalledWith({
      type: "arbeitszeit/week",
      week_start: "2026-11-30",
    });
  });

  it("edits a session through arbeitszeit.edit_session with exact times", async () => {
    const hass = fakeHass();
    const el = await mount(hass);

    click(el, "[data-session=s1] [data-action=edit]");
    await settle(el);
    const start = field(el, "start");
    start.value = "08:15";
    start.dispatchEvent(new Event("input"));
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

  it("shows the integration's validation error inline and keeps the form open", async () => {
    const hass = fakeHass();
    hass.callService.mockRejectedValueOnce(validationError);
    const el = await mount(hass);

    click(el, "[data-session=s1] [data-action=edit]");
    await settle(el);
    click(el, "[data-action=save]");
    await settle(el);
    const start = field(el, "start");
    start.value = "07:00";
    start.dispatchEvent(new Event("input"));
    click(el, "[data-action=save]");
    await settle(el);

    expect(errorText(el)).toBe(
      "Die Sitzung überschneidet sich mit einer anderen Sitzung",
    );
    field(el, "start");
  });

  it("refuses an unreadable time without calling the service", async () => {
    const hass = fakeHass();
    const el = await mount(hass);

    click(el, "[data-session=s1] [data-action=edit]");
    await settle(el);
    const start = field(el, "start");
    start.value = "viertel nach";
    start.dispatchEvent(new Event("input"));
    click(el, "[data-action=save]");
    await settle(el);

    expect(hass.callService).not.toHaveBeenCalled();
    errorText(el);
  });

  it("deletes a session after confirmation", async () => {
    const hass = fakeHass();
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

  it("answers an open review with review_shadow", async () => {
    const hass = fakeHass();
    const el = await mount(hass);

    expect(text(el)).toContain("Erkannt 08:02-12:00");
    click(el, "[data-review=r1] [data-action=confirm]");
    await settle(el);
    click(el, "[data-review=r1] [data-action=reject]");
    await settle(el);

    expect(hass.callService).toHaveBeenNthCalledWith(
      1,
      "arbeitszeit",
      "review_shadow",
      {
        session_id: "r1",
        decision: "confirm",
      },
    );
    expect(hass.callService).toHaveBeenNthCalledWith(
      2,
      "arbeitszeit",
      "review_shadow",
      {
        session_id: "r1",
        decision: "reject",
      },
    );
  });

  it("answers a break question over the websocket", async () => {
    const hass = fakeHass();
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
    const hass = fakeHass();
    const el = await mount(hass);
    const opened = vi.fn();
    el.addEventListener("hass-more-info", (e) =>
      opened((e as CustomEvent).detail),
    );

    click(el, "[data-form=sitzung_nachtragen]");

    expect(opened).toHaveBeenCalledWith({ entityId: "script.late" });
  });

  it("says so when the data cannot be loaded", async () => {
    const hass = fakeHass();
    hass.callWS.mockRejectedValue({
      code: "not_loaded",
      message: "Arbeitszeit ist nicht geladen.",
    });
    const el = await mount(hass);

    expect(errorText(el)).toContain("Arbeitszeit ist nicht geladen.");
  });

  it("marks the narrow layout for the phone app", async () => {
    const el = await mount(fakeHass());
    el.narrow = true;
    await settle(el);

    expect(el.hasAttribute("narrow")).toBe(true);
  });
});

describe("review fixes", () => {
  it("loads the integration's translations once, to show errors in German", async () => {
    const hass = fakeHass();
    await mount(hass);

    expect(hass.loadBackendTranslation).toHaveBeenCalledTimes(1);
    expect(hass.loadBackendTranslation).toHaveBeenCalledWith(
      "exceptions",
      "arbeitszeit",
    );
  });

  it("edits the end of a session that ran past midnight on its own day", async () => {
    const night = structuredClone(WEEK);
    night.days[1].sessions = [
      {
        id: "n1",
        kind: "einsatz",
        date: "2026-12-08",
        start_time: "23:30",
        end_date: "2026-12-09",
        end_time: "00:40",
        note: "",
        source: "manual",
        running: false,
        breaks: [],
      },
    ];
    const hass = fakeHass(night);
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

  it("corrects a review inline with exact times", async () => {
    const hass = fakeHass();
    const el = await mount(hass);

    click(el, "[data-review=r1] [data-action=correct]");
    await settle(el);
    expect(field(el, "start").value).toBe("08:02");
    expect(field(el, "end").value).toBe("12:00");
    const start = field(el, "start");
    start.value = "08:05";
    start.dispatchEvent(new Event("input"));
    const end = field(el, "end");
    end.value = "12:10";
    end.dispatchEvent(new Event("input"));
    click(el, "[data-review=r1] [data-action=save-correction]");
    await settle(el);

    expect(hass.callService).toHaveBeenCalledWith(
      "arbeitszeit",
      "review_shadow",
      {
        session_id: "r1",
        decision: "correct",
        start: "2026-12-07 08:05:00",
        end: "2026-12-07 12:10:00",
      },
    );
  });

  it("shows a refused correction inline and keeps the fields", async () => {
    const hass = fakeHass();
    hass.callService.mockRejectedValueOnce(validationError);
    const el = await mount(hass);

    click(el, "[data-review=r1] [data-action=correct]");
    await settle(el);
    click(el, "[data-review=r1] [data-action=save-correction]");
    await settle(el);

    expect(errorText(el)).toContain("überschneidet sich");
    field(el, "start");
  });

  it("refuses an unreadable correction time without calling the service", async () => {
    const hass = fakeHass();
    const el = await mount(hass);

    click(el, "[data-review=r1] [data-action=correct]");
    await settle(el);
    const end = field(el, "end");
    end.value = "";
    end.dispatchEvent(new Event("input"));
    click(el, "[data-review=r1] [data-action=save-correction]");
    await settle(el);

    expect(hass.callService).not.toHaveBeenCalled();
    errorText(el);
  });

  it("keeps the form script only as a fallback next to the inline correction", async () => {
    const withScript = structuredClone(WEEK);
    withScript.forms.erkennung_korrigieren = "script.fix";
    const hass = fakeHass(withScript);
    const el = await mount(hass);
    const opened = vi.fn();
    el.addEventListener("hass-more-info", (e) =>
      opened((e as CustomEvent).detail),
    );

    click(el, "[data-review=r1] [data-action=correct]"); // inline, not the script
    expect(opened).not.toHaveBeenCalled();
    click(el, "[data-review=r1] [data-action=correct-form]");

    expect(opened).toHaveBeenCalledWith({ entityId: "script.fix" });
  });

  it("reloads when the integration says the data changed", async () => {
    const hass = fakeHass();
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

  it("stops listening when the panel goes away", async () => {
    const hass = fakeHass();
    const el = await mount(hass);

    el.remove();
    await settle(el);

    expect(hass.unsubscribe).toHaveBeenCalledTimes(1);
  });
});
