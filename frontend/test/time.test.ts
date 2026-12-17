import { beforeEach, describe, expect, it } from "vitest";
import "../src/main";
import type { Hass } from "../src/types";
import {
  WEEK,
  fakeHass,
  input,
  openSession,
  press,
  saves,
  settle,
  type FakeHass,
} from "./fixtures";

type El = HTMLElement & { hass?: Hass; updateComplete: Promise<boolean> };

async function panel() {
  const hass = fakeHass();
  const el = document.createElement("arbeitszeit-panel") as El;
  el.hass = hass;
  document.body.appendChild(el);
  await settle(el);
  return { el, hass };
}
async function entry() {
  const mounted = await panel();
  await press(mounted.el, '[data-day="2026-12-11"]');
  await press(mounted.el, "[data-action=add]");
  await press(mounted.el, "[data-action=add-work]");
  return mounted;
}
function write(el: El, name: string, value: string, caret = value.length) {
  const field = input(el, name);
  field.value = value;
  field.setSelectionRange(caret, caret);
  field.dispatchEvent(new Event("input", { bubbles: true }));
  return field;
}
async function leave(el: El, name: string) {
  input(el, name).dispatchEvent(new FocusEvent("blur"));
  await settle(el);
}
const added = (hass: FakeHass) => hass.callService.mock.calls.map((c) => c[2]);

beforeEach(() => (document.body.innerHTML = ""));

describe("typing a time on the number keypad", () => {
  it.each(["8,00", "8.00"])("turns %s into a colon at once", async (typed) => {
    const { el } = await entry();
    const field = write(el, "start", typed, 2);
    expect([field.value, field.selectionStart]).toEqual(["8:00", 2]);
    await settle(el);
    expect(field.value).toBe("8:00");
  });
  it("keeps the cursor when a digit is corrected in the middle", async () => {
    const { el } = await entry();
    write(el, "start", "12:45");
    await settle(el);
    const field = write(el, "start", "12:15", 4);
    await settle(el);
    expect([field.value, field.selectionStart]).toEqual(["12:15", 4]);
  });
  it.each([
    ["8,00", "08:00"],
    ["8.00", "08:00"],
    ["800", "08:00"],
    ["1630", "16:30"],
    ["8,7", "8:7"],
    ["25,00", "25:00"],
    ["abc", "abc"],
  ])("shows %s as %s after leaving the field", async (typed, shown) => {
    const { el } = await entry();
    write(el, "end", typed);
    await leave(el, "end");
    expect(input(el, "end").value).toBe(shown);
  });
  it.each([
    ["8,00", "1630"],
    ["8.00", "16,30"],
    ["800", "16.30"],
  ])("saves %s to %s without leaving the field", async (start, end) => {
    const { el, hass } = await entry();
    write(el, "start", start);
    write(el, "end", end);
    await press(el, "[data-action=save]");
    expect(added(hass)).toEqual([
      { date: "2026-12-11", start: "08:00", end: "16:30", kind: "work" },
    ]);
  });
  it("leaves no trace after leaving untouched fields", async () => {
    const { el, hass } = await panel();
    await openSession(el, "2026-12-07", "s1");
    await leave(el, "start");
    await leave(el, "end");
    hass.callWS.mockImplementation(async () => ({
      ...WEEK,
      week_start: "2026-12-14",
      week_end: "2026-12-20",
    }));
    hass.changed();
    await settle(el);
    expect(el.shadowRoot!.querySelector("[data-editor]")).toBeNull();
  });
  it("formats and saves a time in the session editor", async () => {
    const { el, hass } = await panel();
    await openSession(el, "2026-12-07", "s1");
    write(el, "end", "13,15");
    await leave(el, "end");
    expect(input(el, "end").value).toBe("13:15");
    write(el, "start", "715");
    await press(el, "[data-action=save]");
    expect(saves(hass)).toEqual([
      {
        session_id: "s1",
        start: "2026-12-07 07:15:00",
        end: "2026-12-07 13:15:00",
      },
    ]);
  });
  it("starts afresh after saving a time that was never left", async () => {
    const { el, hass } = await entry();
    write(el, "start", "800").focus();
    write(el, "end", "1630").focus();
    await press(el, "[data-action=save]");
    await press(el, "[data-action=add]");
    await press(el, "[data-action=add]");
    await press(el, "[data-action=add-work]");
    expect([input(el, "start").value, input(el, "end").value]).toEqual([
      "",
      "",
    ]);
    expect(added(hass)).toHaveLength(1);
  });
});
