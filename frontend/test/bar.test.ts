import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import "../src/main";
import type { Hass, SummaryData } from "../src/types";
import {
  RUNNING,
  SUMMARY,
  WEEK,
  click,
  fakeHass,
  press,
  q,
  settle,
  t,
  type FakeHass,
} from "./fixtures";
type El = HTMLElement & {
  hass?: Hass;
  setConfig?(config: Record<string, unknown>): void;
  updateComplete: Promise<boolean>;
};
type State = Pick<SummaryData, "status" | "running" | "token"> &
  Partial<Pick<SummaryData, "away_since" | "paused">>;
async function mount(tag: string, hass: Hass) {
  const el = document.createElement(tag) as El;
  el.setConfig?.({ type: `custom:${tag}` });
  el.hass = hass;
  document.body.appendChild(el);
  await settle(el);
  return el;
}
const answers = (state: State) => ({
  "arbeitszeit/week": { ...WEEK, ...state },
  "arbeitszeit/summary": { ...SUMMARY, ...state },
});
const IDLE: State = { status: "inaktiv", running: null, token: "t0" };
const WORKING: State = {
  status: "arbeitet",
  running: RUNNING,
  token: "t1",
};
const bar = (el: El) => t(q(el, "arbeitszeit-status-bar"));
const barButton = (el: El) =>
  q(el, "arbeitszeit-status-bar button") as HTMLButtonElement | null;
const taps = (hass: FakeHass) =>
  hass.callWS.mock.calls
    .map((c) => c[0] as Record<string, unknown>)
    .filter((m) => m.type === "arbeitszeit/start_stop")
    .map((m) => [m.action, m.shown]);
function serve(hass: FakeHass, state: () => State, tap = async () => ({})) {
  hass.callWS.mockImplementation(async (msg: Record<string, unknown>) =>
    msg.type === "arbeitszeit/start_stop"
      ? tap()
      : structuredClone(answers(state())[msg.type as "arbeitszeit/week"]),
  );
}
let clock = 0;
const later = (ms: number) => (clock += ms);
beforeEach(() => {
  document.body.innerHTML = "";
  history.replaceState(null, "", "/lovelace/0");
  clock = 1000000;
  vi.spyOn(performance, "now").mockImplementation(() => clock);
});
afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
});
function hold(hass: FakeHass, state: () => State) {
  const loads: ((outcome?: "fail") => void)[] = [];
  const tap = vi.fn(async () => ({}));
  hass.callWS.mockImplementation((msg: { type: string }) =>
    msg.type === "arbeitszeit/start_stop"
      ? tap()
      : new Promise((resolve, reject) =>
          loads.push((outcome) =>
            outcome
              ? reject({ message: "Verbindung verloren" })
              : resolve(
                  structuredClone(
                    answers(state())[msg.type as "arbeitszeit/week"],
                  ),
                ),
          ),
        ),
  );
  return { loads, tap };
}
describe.each(["arbeitszeit-panel", "arbeitszeit-summary"])(
  "the bar in %s",
  (tag) => {
    it("offers to start while nothing runs", async () => {
      const hass = fakeHass(answers(IDLE));
      const el = await mount(tag, hass);
      expect(bar(el)).toContain("Inaktiv");
      expect(bar(el)).not.toContain("seit");
      expect(t(barButton(el))).toContain("Starten");
      await press(el, "arbeitszeit-status-bar button");
      expect(taps(hass)).toEqual([["start", "t0"]]);
    });
    it.each(["arbeitet", "weg", "nachfrage"] as const)(
      "offers to stop a work session in state %s",
      async (status) => {
        const hass = fakeHass(
          answers({ status, running: RUNNING, token: "t1" }),
        );
        const el = await mount(tag, hass);
        expect(bar(el)).toContain("seit 08:30 · 0:45 h");
        expect(t(barButton(el))).toContain("Stoppen");
        await press(el, "arbeitszeit-status-bar button");
        expect(taps(hass)).toEqual([["stop", "t1"]]);
      },
    );
    it("shows a running Einsatz without a button", async () => {
      const el = await mount(
        tag,
        fakeHass(answers({ status: "einsatz", running: RUNNING, token: "t1" })),
      );
      expect(bar(el)).toContain("Einsatz seit 08:30 · 0:45 h");
      expect(barButton(el)).toBeNull();
    });
    it("names the day of a session started earlier", async () => {
      const running = {
        ...RUNNING,
        date: "2026-12-08",
        start_time: "22:00",
        started_today: false,
      };
      const el = await mount(
        tag,
        fakeHass(answers({ status: "arbeitet", running, token: "t1" })),
      );
      expect(bar(el)).toContain("seit Dienstag, 22:00");
    });
    it("shows the new state after a change elsewhere", async () => {
      const hass = fakeHass(answers(IDLE));
      const el = await mount(tag, hass);
      hass.callWS.mockImplementation(async (msg: { type: string }) =>
        structuredClone(answers(WORKING)[msg.type as "arbeitszeit/week"]),
      );
      hass.changed();
      await settle(el);
      expect(t(barButton(el))).toContain("Stoppen");
    });
    it("sends one request while one is running and looks blocked", async () => {
      const hass = fakeHass(answers(IDLE));
      let finish!: () => void;
      const el = await mount(tag, hass);
      serve(
        hass,
        () => IDLE,
        () => new Promise((resolve) => (finish = () => resolve({}))),
      );
      click(el, "arbeitszeit-status-bar button");
      click(el, "arbeitszeit-status-bar button");
      await settle(el);
      expect(barButton(el)!.getAttribute("aria-disabled")).toBe("true");
      expect(taps(hass)).toHaveLength(1);
      finish();
      await settle(el);
      expect(barButton(el)!.getAttribute("aria-disabled")).toBe("false");
    });
    it.each([
      ["start", IDLE, WORKING, "stop"],
      ["stop", WORKING, IDLE, "start"],
    ] as const)(
      "ignores a second tap right after %s was answered",
      async (first, before, after, next) => {
        const hass = fakeHass(answers(before));
        const el = await mount(tag, hass);
        let state: State = before;
        serve(
          hass,
          () => state,
          async () => {
            state = after;
            return {};
          },
        );
        await press(el, "arbeitszeit-status-bar button");
        later(900);
        await press(el, "arbeitszeit-status-bar button");
        expect(taps(hass).map((x) => x[0])).toEqual([first]);
        later(200);
        await press(el, "arbeitszeit-status-bar button");
        expect(taps(hass).map((x) => x[0])).toEqual([first, next]);
      },
    );
    it("ignores a tap right after a change pushed from elsewhere", async () => {
      const hass = fakeHass(answers(IDLE));
      const el = await mount(tag, hass);
      serve(hass, () => WORKING);
      hass.changed();
      await settle(el);
      await press(el, "arbeitszeit-status-bar button");
      expect(taps(hass)).toEqual([]);
      later(1001);
      await press(el, "arbeitszeit-status-bar button");
      expect(taps(hass)).toEqual([["stop", "t1"]]);
    });
    it("ignores a key that repeats while held", async () => {
      const el = await mount(tag, fakeHass(answers(IDLE)));
      const down = (key: string, repeat: boolean) => {
        const event = new KeyboardEvent("keydown", {
          key,
          repeat,
          bubbles: true,
          cancelable: true,
        });
        barButton(el)!.dispatchEvent(event);
        return event.defaultPrevented;
      };
      expect([down("Enter", true), down(" ", true)]).toEqual([true, true]);
      expect([down("Enter", false), down("Tab", true)]).toEqual([false, false]);
    });
    it("counts the second from the arrival of the new state", async () => {
      const el = await mount(tag, fakeHass(answers(IDLE)));
      const { loads, tap } = hold(
        el.hass as unknown as FakeHass,
        () => WORKING,
      );
      await press(el, "arbeitszeit-status-bar button");
      later(5000);
      await press(el, "arbeitszeit-status-bar button");
      expect(tap).toHaveBeenCalledTimes(1);
      loads[0]();
      await settle(el);
      later(900);
      await press(el, "arbeitszeit-status-bar button");
      expect(tap).toHaveBeenCalledTimes(1);
      later(200);
      await press(el, "arbeitszeit-status-bar button");
      expect(tap).toHaveBeenCalledTimes(2);
    });
    it("stays blocked until a push that overtook the reload answers", async () => {
      const el = await mount(tag, fakeHass(answers(IDLE)));
      const hass = el.hass as unknown as FakeHass;
      const { loads } = hold(hass, () => WORKING);
      await press(el, "arbeitszeit-status-bar button");
      hass.changed();
      await settle(el);
      loads[0]();
      await settle(el);
      expect(barButton(el)!.getAttribute("aria-disabled")).toBe("true");
      loads[1]();
      await settle(el);
      expect(barButton(el)!.getAttribute("aria-disabled")).toBe("false");
      expect(t(barButton(el))).toContain("Stoppen");
    });
    it.each(["tap", "reload"])(
      "frees itself after ten seconds when the %s never answers",
      async (hanging) => {
        const el = await mount(tag, fakeHass(answers(IDLE)));
        const { tap } = hold(el.hass as unknown as FakeHass, () => IDLE);
        if (hanging === "tap")
          tap.mockImplementationOnce(() => new Promise(() => {}));
        vi.useFakeTimers({ toFake: ["setTimeout"] });
        click(el, "arbeitszeit-status-bar button");
        await vi.advanceTimersByTimeAsync(0);
        later(9999);
        click(el, "arbeitszeit-status-bar button");
        await vi.advanceTimersByTimeAsync(9999);
        expect(tap).toHaveBeenCalledTimes(1);
        expect(barButton(el)!.getAttribute("aria-disabled")).toBe("true");
        later(2);
        await vi.advanceTimersByTimeAsync(2);
        expect(barButton(el)!.getAttribute("aria-disabled")).toBe("false");
        click(el, "arbeitszeit-status-bar button");
        await vi.advanceTimersByTimeAsync(0);
        expect(tap).toHaveBeenCalledTimes(2);
      },
    );
    it("keeps the lock and the data when the reload fails", async () => {
      const el = await mount(tag, fakeHass(answers(IDLE)));
      const hass = el.hass as unknown as FakeHass;
      const { loads, tap } = hold(hass, () => WORKING);
      await press(el, "arbeitszeit-status-bar button");
      loads[0]("fail");
      await settle(el);
      expect(t(q(el, "[data-error]"))).toContain("Verbindung verloren");
      expect(bar(el)).toContain("Inaktiv");
      later(20000);
      hass.changed();
      await settle(el);
      loads[1]();
      await settle(el);
      later(900);
      await press(el, "arbeitszeit-status-bar button");
      expect(tap).toHaveBeenCalledTimes(1);
    });
    it("works after translations that answered out of order", async () => {
      const hass = fakeHass(answers(IDLE));
      const translated: (() => void)[] = [];
      hass.loadBackendTranslation = vi.fn(
        () =>
          new Promise((resolve) =>
            translated.push(() => resolve(hass.localize)),
          ),
      ) as unknown as FakeHass["loadBackendTranslation"];
      const el = await mount(tag, hass);
      hass.changed();
      el.hass = { ...hass };
      await settle(el);
      translated.reverse().forEach((done) => done());
      await settle(el);
      await press(el, "arbeitszeit-status-bar button");
      expect(taps(hass)).toEqual([["start", "t0"]]);
    });
    it("drops the refusal at the second change, even while reloading", async () => {
      const el = await mount(tag, fakeHass(answers(IDLE)));
      const hass = el.hass as unknown as FakeHass;
      let state: State = WORKING;
      const { loads, tap } = hold(hass, () => state);
      tap.mockRejectedValueOnce({ message: "Abgelehnt" });
      await press(el, "arbeitszeit-status-bar button");
      hass.changed();
      await settle(el);
      loads[1]();
      await settle(el);
      expect(t(q(el, "arbeitszeit-status-bar [role=alert]"))).toContain(
        "Abgelehnt",
      );
      state = IDLE;
      hass.changed();
      await settle(el);
      loads[2]();
      await settle(el);
      expect(q(el, "arbeitszeit-status-bar [role=alert]")).toBeNull();
    });
    it("shows a refusal and the real state, until that changes again", async () => {
      const hass = fakeHass(
        answers(IDLE),
        {},
        {
          "component.arbeitszeit.exceptions.state_changed.message":
            "Der Stand hat sich inzwischen geändert.",
        },
      );
      const el = await mount(tag, hass);
      let state: State = IDLE;
      serve(
        hass,
        () => state,
        async () => {
          state = WORKING;
          throw {
            translation_domain: "arbeitszeit",
            translation_key: "state_changed",
          };
        },
      );
      await press(el, "arbeitszeit-status-bar button");
      expect(t(q(el, "arbeitszeit-status-bar [role=alert]"))).toContain(
        "Der Stand hat sich inzwischen geändert.",
      );
      expect(t(barButton(el))).toContain("Stoppen");
      state = IDLE;
      hass.changed();
      await settle(el);
      expect(q(el, "arbeitszeit-status-bar [role=alert]")).toBeNull();
    });
  },
);
describe("the panel", () => {
  it("puts the bar above the week", async () => {
    const el = await mount("arbeitszeit-panel", fakeHass(answers(IDLE)));
    const main = q(el, "main")!;
    expect(
      main.querySelector("arbeitszeit-status-bar, [data-day]")!.tagName,
    ).toBe("ARBEITSZEIT-STATUS-BAR");
  });
});
describe.each(["arbeitszeit-summary", "arbeitszeit-week"])(
  "a tap on %s",
  (tag) => {
    const withPanel = () =>
      Object.assign(fakeHass(), { panels: { arbeitszeit: {} } });
    let moved: ReturnType<typeof vi.fn<(event: Event) => void>>;
    beforeEach(() => {
      moved = vi.fn<(event: Event) => void>();
      window.addEventListener("location-changed", moved, { once: true });
    });
    it("opens the panel", async () => {
      const el = await mount(tag, withPanel());
      click(el, ".card");
      expect(location.pathname).toBe("/arbeitszeit");
      expect(moved).toHaveBeenCalledTimes(1);
    });
    it("can be done with the keyboard through a link", async () => {
      const el = await mount(tag, withPanel());
      const link = q(el, "a[href='/arbeitszeit']") as HTMLAnchorElement;
      expect(link).not.toBeNull();
      expect(link.querySelector("button")).toBeNull();
      link.click();
      expect(location.pathname).toBe("/arbeitszeit");
      expect(moved).toHaveBeenCalledTimes(1);
    });
    it("does nothing without the panel", async () => {
      const el = await mount(tag, fakeHass());
      click(el, ".card");
      expect(q(el, "a")).toBeNull();
      expect(location.pathname).toBe("/lovelace/0");
    });
    it("does nothing inside the panel", async () => {
      history.replaceState(null, "", "/arbeitszeit");
      const el = await mount(tag, withPanel());
      click(el, ".card");
      expect(q(el, "a")).toBeNull();
      expect(moved).not.toHaveBeenCalled();
    });
  },
);
describe("a tap on the button of the card", () => {
  it("starts without opening the panel", async () => {
    const hass = Object.assign(fakeHass(answers(IDLE)), {
      panels: { arbeitszeit: {} },
    });
    const el = await mount("arbeitszeit-summary", hass);
    await press(el, "arbeitszeit-status-bar button");
    expect(taps(hass)).toHaveLength(1);
    expect(location.pathname).toBe("/lovelace/0");
  });
});
describe("the card with every tile switched off", () => {
  const off = { show_today: false, show_week: false, show_balance: false };
  it("still opens by tap and offers a named link", async () => {
    const hass = Object.assign(fakeHass(), { panels: { arbeitszeit: {} } });
    const el = document.createElement("arbeitszeit-summary") as El;
    el.setConfig!({ type: "custom:arbeitszeit-summary", ...off });
    el.hass = hass;
    document.body.appendChild(el);
    await settle(el);
    expect(t(q(el, "a[href='/arbeitszeit']")).trim()).toBe(
      "Arbeitszeit öffnen",
    );
    click(el, ".card");
    expect(location.pathname).toBe("/arbeitszeit");
  });
});

describe.each(["arbeitszeit-panel", "arbeitszeit-summary"])(
  "away and paused in %s",
  (tag) => {
    it.each(["weg", "nachfrage"] as const)(
      "says since when the user is away in state %s",
      async (status) => {
        const el = await mount(
          tag,
          fakeHass(answers({ ...WORKING, status, away_since: "12:05" })),
        );
        expect(bar(el)).toContain("Weg seit 12:05");
        expect(bar(el)).not.toContain("Nachfrage");
        expect(bar(el)).toContain("seit 08:30 · 0:45 h");
        expect(t(barButton(el))).toContain("Stoppen");
      },
    );
    it("keeps the plain word while no away time is known", async () => {
      const el = await mount(
        tag,
        fakeHass(answers({ ...WORKING, status: "nachfrage" })),
      );
      expect(bar(el)).toContain("Nachfrage");
      expect(bar(el)).not.toContain("Weg seit");
    });
    it("says why an idle bar does not start by itself", async () => {
      const hass = fakeHass(answers({ ...IDLE, paused: true }));
      const el = await mount(tag, hass);
      expect(bar(el)).toContain(
        "Inaktiv · startet erst wieder automatisch, wenn du den Schreibtisch kurz verlässt",
      );
      await press(el, "arbeitszeit-status-bar button");
      expect(taps(hass)).toEqual([["start", "t0"]]);
    });
    it("stays silent about pausing while something runs", async () => {
      const el = await mount(
        tag,
        fakeHass(answers({ ...WORKING, paused: true })),
      );
      expect(bar(el)).not.toContain("startet erst wieder");
    });
    it("shows the plain idle state when start is not paused", async () => {
      const el = await mount(tag, fakeHass(answers(IDLE)));
      expect(bar(el)).not.toContain("startet erst wieder");
    });
  },
);
