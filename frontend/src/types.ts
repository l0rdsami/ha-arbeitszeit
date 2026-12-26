export interface BreakView {
  id: string;
  start_time: string;
  end_time: string;
  status: "pending" | "deducted" | "kept";
}
export interface SessionView {
  id: string;
  kind: "work" | "einsatz";
  date: string;
  start_time: string;
  end_date: string | null;
  end_time: string | null;
  note: string;
  source: string;
  running: boolean;
  ends_with_alarm: boolean;
  alarm_unanswered: boolean;
  confirmed: boolean;
  no_credit: boolean;
  employer_minutes: number | null;
  crosses_cutoff: boolean;
  too_long: boolean;
  credit_date: string | null;
  credit_question: boolean;
  credited_h: number | null;
  lasted_h: number | null;
  breaks: BreakView[];
}
export interface CarriedCall {
  date: string;
  start_time: string;
  hours: number;
}
export interface GapView {
  break_id: string;
  from: number;
  to: number;
}
export interface BlockView {
  session_id: string;
  kind: "work" | "einsatz";
  confirmed: boolean;
  date: string;
  start_time: string;
  from: number;
  to: number;
  gaps: GapView[];
}
export interface Correction {
  id: string;
  hours: number;
  reason: string;
}
export interface AbsenceRange {
  first: string;
  last: string;
  days: number;
}
export interface DayView {
  date: string;
  target_h: number;
  worked_h: number;
  einsatz_credit_h: number;
  office_h: number | null;
  recorded_h: number;
  booked_h: number | null;
  diff_h: number | null;
  before_start: boolean;
  booked_note: string | null;
  absence: string | null;
  absence_range: AbsenceRange | null;
  holiday: string | null;
  corrections: Correction[];
  carried: CarriedCall[];
  blocks: BlockView[];
  sessions: SessionView[];
}
export interface UnbookedDay {
  date: string;
  recorded_h: number;
  buerotag: boolean;
}
export interface PendingBreak {
  id: string;
  session_id: string;
  date: string;
  start_time: string;
  end_time: string;
}
export interface EinsatzQuestion {
  kind: "credit_day" | "unconfirmed";
  session_id: string;
  date: string;
  start_time: string;
  end_time: string;
}
export interface StoredCorrection extends Correction {
  date: string;
}
export type Status = "inaktiv" | "arbeitet" | "weg" | "nachfrage" | "einsatz";
export interface Running {
  id: string;
  date: string;
  start_time: string;
  started_today: boolean;
  worked_h: number;
}
export interface Current {
  status: Status;
  running: Running | null;
  token: string;
  away_since: string | null;
  paused: boolean;
  today_figures?: { counted_h: number; target_h: number; counting: boolean };
}
export interface Planned extends AbsenceRange {
  kind: string;
}
export interface OpenQuestion {
  kind: "away" | "check";
  session_id: string;
  asked: number;
  since: string;
}
export interface WeekData extends Current {
  week_start: string;
  week_end: string;
  today: string;
  crediting: boolean;
  balance_h: number;
  balance_start: { date: string; hours: number };
  corrections: StoredCorrection[];
  einsatz_questions: EinsatzQuestion[];
  totals: Figures;
  difference_h: number | null;
  days: DayView[];
  planned?: Planned[];
  unbooked_before: UnbookedDay[];
  pending_breaks: PendingBreak[];
  question: OpenQuestion | null;
}
export interface Hass {
  panels?: Record<string, unknown>;
  localize(key: string, values?: Record<string, unknown>): string;
  loadBackendTranslation(
    category: string,
    integration?: string,
  ): Promise<unknown>;
  connection: {
    subscribeMessage<T>(
      callback: (message: T) => void,
      subscribeMessage: Record<string, unknown>,
    ): Promise<() => void>;
  };
  callWS<T>(message: Record<string, unknown>): Promise<T>;
  callService(
    domain: string,
    service: string,
    data?: Record<string, unknown>,
  ): Promise<unknown>;
}
export interface Figures {
  worked_h: number;
  credit_h: number;
  target_h: number;
  delta_h: number;
}
export interface SummaryData extends Current {
  running_since: string | null;
  today: Figures;
  week: Figures;
  balance_h: number;
  balance_incl_today_h: number;
}
export interface DetectionData {
  verdict: "arbeit" | "pc_aktiv" | "unbekannt" | "keine_arbeit";
  reasons: string[];
  signals: Record<string, boolean | null>;
  power_w: number | null;
  baseline_w: number | null;
  paused: boolean;
}
