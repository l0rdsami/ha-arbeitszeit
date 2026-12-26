import { describe, expect, it, vi } from "vitest";
import {
  buildEditSession,
  errorMessage,
  hoursPreview,
  validTime,
} from "../src/logic/edit";
import type { SessionView } from "../src/types";
const session: SessionView = {
  id: "abc",
  kind: "work",
  date: "2026-12-07",
  start_time: "08:00",
  end_date: "2026-12-07",
  end_time: "12:00",
  note: "",
  source: "manual",
  running: false,
  ends_with_alarm: false,
  alarm_unanswered: false,
  confirmed: true,
  no_credit: false,
  employer_minutes: null,
  crosses_cutoff: false,
  too_long: false,
  credit_date: null,
  credit_question: false,
  credited_h: null,
  lasted_h: null,
  breaks: [],
};
describe("validTime", () => {
  it.each(["08:00", "8:05", "23:59", "00:00", "12", "9"])(
    "accepts %s",
    (text) => {
      expect(validTime(text)).toBe(true);
    },
  );
  it.each(["", "24:00", "12:60", "abc", "24", "12:5"])("rejects %s", (text) => {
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
  it("sends nothing for fields that were never touched", () => {
    expect(buildEditSession(session, { note: "Plan" })).toEqual({
      session_id: "abc",
      note: "Plan",
    });
  });
  it("takes a typed end before the start as the following day", () => {
    expect(buildEditSession(session, { end: "07:00" })).toEqual({
      session_id: "abc",
      end: "2026-12-08 07:00:00",
    });
  });
  it("keeps the chosen day, even with the end before the start", () => {
    expect(buildEditSession(session, { end: "07:00", endDay: 0 })).toEqual({
      session_id: "abc",
      end: "2026-12-07 07:00:00",
    });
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
describe("overnight sessions", () => {
  const night: SessionView = {
    ...session,
    date: "2026-12-08",
    start_time: "23:30",
    end_date: "2026-12-09",
    end_time: "00:40",
    kind: "einsatz",
  };
  it("sends the end on the day the session ended", () => {
    expect(
      buildEditSession(night, { start: "23:30", end: "00:50", note: "" }),
    ).toEqual({ session_id: "abc", end: "2026-12-09 00:50:00" });
  });
  it("sends the start on the day it began", () => {
    expect(
      buildEditSession(night, { start: "23:15", end: "00:40", note: "" }),
    ).toEqual({ session_id: "abc", start: "2026-12-08 23:15:00" });
  });
  it("leaves the stored day of a typed time alone", () => {
    expect(buildEditSession(night, { end: "23:50" })).toEqual({
      session_id: "abc",
      end: "2026-12-09 23:50:00",
    });
  });
  it("sends only the start when only the start was typed", () => {
    expect(buildEditSession(night, { start: "00:10" })).toEqual({
      session_id: "abc",
      start: "2026-12-08 00:10:00",
    });
  });
  it("puts the start on the following day when chosen", () => {
    expect(buildEditSession(night, { start: "00:10", startDay: 1 })).toEqual({
      session_id: "abc",
      start: "2026-12-09 00:10:00",
    });
  });
  it("ends a running session on the next day when the end lies before the start", () => {
    const running = {
      ...session,
      start_time: "22:00",
      end_date: null,
      end_time: null,
      running: true,
    };
    expect(buildEditSession(running, { end: "00:30" })).toEqual({
      session_id: "abc",
      end: "2026-12-08 00:30:00",
    });
  });
  it("keeps a running session's end alone", () => {
    const running = {
      ...session,
      end_date: null,
      end_time: null,
      running: true,
    };
    expect(
      buildEditSession(running, { start: "08:00", end: "09:00", note: "" }),
    ).toEqual({ session_id: "abc", end: "2026-12-07 09:00:00" });
  });
});
describe("errorMessage with the real shape of a service validation error", () => {
  const real = {
    code: "service_validation_error",
    message: "Validation error: The session overlaps an existing session",
    translation_domain: "arbeitszeit",
    translation_key: "session_overlap",
    translation_placeholders: { name: "x" },
  };
  it("shows the translation of the integration in the user's language", () => {
    const localize = vi.fn((key: string) =>
      key === "component.arbeitszeit.exceptions.session_overlap.message"
        ? "Die Sitzung überschneidet sich mit einer anderen"
        : "",
    );
    expect(errorMessage(real, localize)).toBe(
      "Die Sitzung überschneidet sich mit einer anderen",
    );
    expect(localize).toHaveBeenCalledWith(
      "component.arbeitszeit.exceptions.session_overlap.message",
      { name: "x" },
    );
  });
  it("falls back to the message without the prefix", () => {
    expect(errorMessage(real, () => "")).toBe(
      "The session overlaps an existing session",
    );
    expect(errorMessage(real)).toBe("The session overlaps an existing session");
  });
  it("leaves other integrations' translation keys alone", () => {
    const localize = vi.fn(() => "falsch");
    const other = { ...real, translation_domain: "other" };
    expect(errorMessage(other, localize)).toBe(
      "The session overlaps an existing session",
    );
    expect(localize).not.toHaveBeenCalled();
  });
});
describe("hoursPreview", () => {
  it.each([
    ["7,45", "7:27"],
    ["7.45", "7:27"],
    ["7", "7:00"],
    ["12", "12:00"],
    [".5", "0:30"],
    [" 7,5 ", "7:30"],
    ["0,0084", "0:01"],
    ["0,0083", "0:00"],
  ])("reads %s as %s", (typed, shown) => {
    expect(hoursPreview(typed, false)).toBe(shown);
  });
  it.each(["", "abc", "7:75", "7,4,5", "-1", "−1,5"])(
    "shows nothing for %s where no negative hours are allowed",
    (typed) => {
      expect(hoursPreview(typed, false)).toBeNull();
    },
  );
  it.each([
    ["-1,25", "−1:15"],
    ["−1,25", "−1:15"],
    ["+0,25", "0:15"],
    ["-0:30", "−0:30"],
  ])("reads %s as %s where negative hours are allowed", (typed, shown) => {
    expect(hoursPreview(typed, true)).toBe(shown);
  });
  it("shows nothing for hours the backend refuses above the limit", () => {
    expect(hoursPreview("24", false, 24)).toBe("24:00");
    expect(hoursPreview("24,01", false, 24)).toBeNull();
    expect(hoursPreview("25", false, 24)).toBeNull();
    expect(hoursPreview("24:01", false, 24)).toBeNull();
    expect(hoursPreview("25", false)).toBe("25:00");
  });
  it("shows nothing for a clock time that needs no explanation", () => {
    expect(hoursPreview("7:27", false)).toBeNull();
    expect(hoursPreview("−1:15", true)).toBeNull();
  });
});
