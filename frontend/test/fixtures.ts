import { expect, vi } from "vitest";
import type { DetectionData, Hass, SummaryData, WeekData } from "../src/types";
export const RUNNING = {
  id: "r1",
  date: "2026-12-09",
  start_time: "08:30",
  started_today: true,
  worked_h: 0.75,
};
export const SUMMARY: SummaryData = {
  status: "arbeitet",
  running: RUNNING,
  token: "t1",
  away_since: null,
  paused: false,
  running_since: "2026-12-09T07:30:00+00:00",
  today: { worked_h: 4, credit_h: 0, target_h: 7 },
  week: { worked_h: 7.5, credit_h: 0.75, target_h: 35 },
  today_figures: { counted_h: 4, target_h: 7, counting: true },
};
export const DETECTION: DetectionData = {
  verdict: "arbeit",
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
  paused: false,
};
export const day = (i: number, over: Record<string, unknown> = {}) => ({
  date: `2026-12-${String(7 + i).padStart(2, "0")}`,
  target_h: i < 5 ? 7 : 0,
  worked_h: 0,
  einsatz_credit_h: 0,
  absence: null,
  absence_range: null,
  holiday: null,
  carried: [],
  blocks: [],
  sessions: [],
  ...over,
});
export const session = (id: string, over: Record<string, unknown> = {}) => ({
  id,
  kind: "work" as const,
  date: "2026-12-07",
  start_time: "08:00",
  end_time: "12:00",
  note: "",
  source: "manual",
  running: false,
  ends_with_alarm: false,
  alarm_unanswered: false,
  confirmed: true,
  no_credit: false,
  employer_minutes: null,
  open: false,
  estimated: false,
  credited_h: null,
  lasted_h: null,
  credit_date:
    over.kind === "einsatz" ? ((over.date ?? "2026-12-07") as string) : null,
  breaks: [],
  ...over,
  end_date: (over.end_date ?? over.date ?? "2026-12-07") as string | null,
});
export const WEEK: WeekData = {
  week_start: "2026-12-07",
  week_end: "2026-12-13",
  today: "2026-12-09",
  crediting: true,
  status: "inaktiv",
  running: null,
  token: "t0",
  away_since: null,
  paused: false,
  question: null,
  today_figures: { counted_h: 0, target_h: 7, counting: true },
  planned: [],
  einsatz_questions: [],
  total: { booked_h: 9, worked_h: 12 + 25 / 60, open_weeks: [] },
  totals: { worked_h: 7.5, credit_h: 0.75, target_h: 35 },
  days: [
    day(0, {
      worked_h: 4,
      sessions: [
        session("s1", {
          breaks: [
            {
              id: "b1",
              start_time: "10:00",
              end_time: "10:30",
              status: "pending",
            },
          ],
        }),
      ],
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
  booking: {
    week_start: "2026-12-07",
    recorded_h: 8.25,
    booked_h: null,
    before: null,
  },
  pending_breaks: [
    {
      id: "b1",
      session_id: "s1",
      date: "2026-12-07",
      start_time: "10:00",
      end_time: "10:30",
    },
  ],
};
export type FakeHass = Hass & {
  callWS: ReturnType<typeof vi.fn>;
  callService: ReturnType<typeof vi.fn>;
  subscribeMessage: ReturnType<typeof vi.fn>;
  unsubscribe: ReturnType<typeof vi.fn>;
  loadBackendTranslation: ReturnType<typeof vi.fn>;
  changed(): void;
};
export function fakeHass(
  answers: Record<string, unknown> = {},
  failing: Record<string, unknown> = {},
  german: Record<string, string> = {},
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
  const localize = vi.fn((key: string) => german[key] ?? "");
  const loadBackendTranslation = vi.fn(async () => localize);
  return {
    callWS,
    callService,
    localize,
    loadBackendTranslation,
    connection: { subscribeMessage },
    changed: () => push({}),
    unsubscribe,
    subscribeMessage,
  } as unknown as FakeHass;
}
const queued = new WeakMap<FakeHass, (() => unknown)[]>();
export function nextSave(hass: FakeHass, answer: () => unknown) {
  const known = queued.get(hass);
  if (known) return void known.push(answer);
  const queue = [answer];
  queued.set(hass, queue);
  const rest = hass.callWS.getMockImplementation() as (
    msg: Record<string, unknown>,
  ) => Promise<unknown>;
  hass.callWS.mockImplementation(async (msg: Record<string, unknown>) =>
    msg.type === "arbeitszeit/save_session" && queue.length
      ? queue.shift()!()
      : rest(msg),
  );
}
export async function settle(el: { updateComplete: Promise<boolean> }) {
  for (let i = 0; i < 5; i++) {
    await new Promise((r) => setTimeout(r, 0));
    await el.updateComplete;
  }
}
export const text = (el: HTMLElement) =>
  el.shadowRoot!.textContent!.replace(/\s+/g, " ");
export const t = (node: Element | null) => {
  expect(node, "element not found").not.toBeNull();
  return node!.textContent!.replace(/\s+/g, " ");
};
export const q = (el: HTMLElement, selector: string) =>
  el.shadowRoot!.querySelector(selector) as HTMLElement | null;
export const qa = (el: HTMLElement, selector: string) =>
  [...el.shadowRoot!.querySelectorAll(selector)] as HTMLElement[];
export const coloured = (el: HTMLElement) =>
  qa(el, "button.primary")
    .filter((b) => !b.closest("[hidden]"))
    .filter((b) => !q(el, ".conflict") || b.closest(".conflict[data-next]"));
export function click(el: HTMLElement, selector: string) {
  const node = q(el, selector);
  expect(node, `nothing matches ${selector}`).not.toBeNull();
  node!.click();
}
export function type(el: HTMLElement, name: string, value: string) {
  const node = q(el, `[data-field=${name}]`) as HTMLInputElement | null;
  expect(node, `no field ${name}`).not.toBeNull();
  node!.value = value;
  node!.dispatchEvent(new Event("input", { bubbles: true }));
}
export async function openSession(
  el: HTMLElement & { updateComplete: Promise<boolean> },
  date: string,
  id: string,
) {
  const dayButton = q(el, `[data-day="${date}"]`)!;
  if (dayButton.getAttribute("aria-expanded") !== "true") dayButton.click();
  await settle(el);
  click(el, `[data-session="${id}"]`);
  await settle(el);
}
export async function press(
  el: HTMLElement & { updateComplete: Promise<boolean> },
  selector: string,
) {
  click(el, selector);
  await settle(el);
}
export const input = (el: HTMLElement, name: string) =>
  q(el, `[data-field="${name}"]`) as HTMLInputElement;
export function check(el: HTMLElement, name: string, value: boolean) {
  const node = input(el, name);
  expect(node, `no field ${name}`).not.toBeNull();
  node.checked = value;
  node.dispatchEvent(new Event("change", { bubbles: true }));
}
const sent = (hass: FakeHass) =>
  hass.callWS.mock.calls
    .map((c) => c[0] as Record<string, unknown>)
    .filter((m) => m.type === "arbeitszeit/save_session");
export const saves = (hass: FakeHass) =>
  sent(hass).map(({ type: _type, shown: _shown, ...fields }) => fields);
export const shownOf = (hass: FakeHass) => sent(hass).map((m) => m.shown);
