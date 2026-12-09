import { describe, expect, it } from "vitest";
import { buildEditSession, errorMessage, validTime } from "../src/logic/edit";
import type { SessionView } from "../src/types";

const session: SessionView = {
  id: "abc",
  kind: "work",
  date: "2026-12-07",
  start_time: "08:00",
  end_time: "12:00",
  note: "",
  source: "manual",
  running: false,
  breaks: [],
};

describe("validTime", () => {
  it.each(["08:00", "8:05", "23:59", "00:00"])("accepts %s", (text) => {
    expect(validTime(text)).toBe(true);
  });
  it.each(["", "24:00", "12:60", "abc", "12", "12:5"])("rejects %s", (text) => {
    expect(validTime(text)).toBe(false);
  });
});

describe("buildEditSession", () => {
  it("sends exact local times of the session's day, only what changed", () => {
    expect(
      buildEditSession(session, { start: "08:15", end: "12:00", note: "" }),
    ).toEqual({ session_id: "abc", start: "2026-12-07 08:15:00" });
    expect(
      buildEditSession(session, { start: "08:00", end: "12:30", note: "" }),
    ).toEqual({ session_id: "abc", end: "2026-12-07 12:30:00" });
    expect(
      buildEditSession(session, { start: "08:00", end: "12:00", note: "Plan" }),
    ).toEqual({ session_id: "abc", note: "Plan" });
  });
  it("pads a single-digit hour", () => {
    expect(
      buildEditSession(session, { start: "7:05", end: "12:00", note: "" }),
    ).toEqual({ session_id: "abc", start: "2026-12-07 07:05:00" });
  });
  it("returns null when nothing changed", () => {
    expect(
      buildEditSession(session, { start: "08:00", end: "12:00", note: "" }),
    ).toBeNull();
  });
  it("leaves the end of a running session alone when it is left empty", () => {
    const running = { ...session, end_time: null, running: true };
    expect(
      buildEditSession(running, { start: "08:30", end: "", note: "" }),
    ).toEqual({ session_id: "abc", start: "2026-12-07 08:30:00" });
  });
  it("lets an end before the start through: the integration judges that", () => {
    expect(
      buildEditSession(session, { start: "08:00", end: "07:00", note: "" }),
    ).toEqual({ session_id: "abc", end: "2026-12-07 07:00:00" });
  });
});

describe("errorMessage", () => {
  it("shows the integration's German message as it is", () => {
    expect(
      errorMessage({
        code: "service_validation_error",
        message: "Ende liegt vor Beginn",
      }),
    ).toBe("Ende liegt vor Beginn");
  });
  it("accepts an Error and a plain string", () => {
    expect(errorMessage(new Error("kaputt"))).toBe("kaputt");
    expect(errorMessage("so nicht")).toBe("so nicht");
  });
  it("says it in German when there is nothing to show", () => {
    expect(errorMessage(undefined)).toBe("Unbekannter Fehler");
    expect(errorMessage({})).toBe("Unbekannter Fehler");
  });
});
