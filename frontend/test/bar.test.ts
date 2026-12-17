import { beforeEach, describe, expect, it, vi } from "vitest";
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
type State = Pick<SummaryData, "status" | "running">;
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
const IDLE: State = { status: "inaktiv", running: null };
const WORKING: State = { status: "arbeitet", running: RUNNING };
const bar = (el: El) => t(q(el, "arbeitszeit-status-bar"));
const barButton = (el: El) =>
  q(el, "arbeitszeit-status-bar button") as HTMLButtonElement | null;
const services = (hass: FakeHass) => hass.callService.mock.calls;
beforeEach(() => {
  document.body.innerHTML = "";
  history.replaceState(null, "", "/lovelace/0");
});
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
      expect(services(hass)).toEqual([["arbeitszeit", "start", {}]]);
    });
    it.each(["arbeitet", "weg", "nachfrage"] as const)(
      "offers to stop a work session in state %s",
      async (status) => {
        const hass = fakeHass(answers({ status, running: RUNNING }));
        const el = await mount(tag, hass);
        expect(bar(el)).toContain("seit 08:30 · 0:45 h");
        expect(t(barButton(el))).toContain("Stoppen");
        await press(el, "arbeitszeit-status-bar button");
        expect(services(hass)).toEqual([["arbeitszeit", "stop", {}]]);
      },
    );
    it("shows a running Einsatz without a button", async () => {
      const el = await mount(
        tag,
        fakeHass(answers({ status: "einsatz", running: RUNNING })),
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
        fakeHass(answers({ status: "arbeitet", running })),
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
    it("sends one request for a double tap", async () => {
      const hass = fakeHass(answers(IDLE));
      let finish!: () => void;
      hass.callService.mockImplementation(
        () => new Promise<void>((resolve) => (finish = resolve)),
      );
      const el = await mount(tag, hass);
      click(el, "arbeitszeit-status-bar button");
      click(el, "arbeitszeit-status-bar button");
      await settle(el);
      expect(barButton(el)!.getAttribute("aria-disabled")).toBe("true");
      expect(services(hass)).toHaveLength(1);
      finish();
      await settle(el);
      expect(barButton(el)!.getAttribute("aria-disabled")).toBe("false");
    });
    it("shows a refusal in German beside the button and the real state", async () => {
      const hass = fakeHass(
        answers(IDLE),
        {},
        {
          "component.arbeitszeit.exceptions.session_already_open.message":
            "Es läuft bereits eine Sitzung.",
        },
      );
      const el = await mount(tag, hass);
      hass.callService.mockImplementation(async () => {
        hass.callWS.mockImplementation(async (msg: { type: string }) =>
          structuredClone(answers(WORKING)[msg.type as "arbeitszeit/week"]),
        );
        throw {
          translation_domain: "arbeitszeit",
          translation_key: "session_already_open",
        };
      });
      await press(el, "arbeitszeit-status-bar button");
      expect(t(q(el, "arbeitszeit-status-bar [role=alert]"))).toContain(
        "Es läuft bereits eine Sitzung.",
      );
      expect(t(barButton(el))).toContain("Stoppen");
      expect(services(hass)).toEqual([["arbeitszeit", "start", {}]]);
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
    expect(services(hass)).toHaveLength(1);
    expect(location.pathname).toBe("/lovelace/0");
  });
});
