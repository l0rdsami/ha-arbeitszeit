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
  credit_date: string | null;
  open?: boolean;
  estimated?: boolean;
  credited_h: number | null;
  lasted_h: number | null;
  breaks: BreakView[];
}
export interface CarriedCall {
  date: string;
  start_time: string;
  hours: number;
  estimated?: boolean;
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
  einsatz_estimated_h?: number;
  absence: string | null;
  absence_range: AbsenceRange | null;
  holiday: string | null;
  carried: CarriedCall[];
  blocks: BlockView[];
  sessions: SessionView[];
}
export interface WeekTotal {
  week_start: string;
  recorded_h: number;
  booked_h: number | null;
  open_h?: number;
  entries?: string[];
}
export interface Booking extends WeekTotal {
  before: WeekTotal | null;
}
export interface PendingBreak {
  id: string;
  session_id: string;
  date: string;
  start_time: string;
  end_time: string;
}
export interface EinsatzQuestion {
  kind: "open" | "unconfirmed" | "credit_day";
  estimate_h?: number;
  form_handed_in?: string | null;
  shown?: Record<string, unknown>;
  session_id: string;
  date: string;
  start_time: string;
  end_time: string;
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
export interface OpenGap {
  session_id: string;
  previous_id: string | null;
  from: string;
  to: string;
}
export interface OverviewWeek {
  week_start: string;
  worked_h: number;
  booked_h: number | null;
  open_h: number;
  calls: number;
  off: string | null;
}
export interface OverviewData {
  today: string;
  start_date: string;
  weeks: OverviewWeek[];
}
export interface WeekData extends Current {
  week_start: string;
  week_end: string;
  today: string;
  crediting: boolean;
  total?: {
    booked_h: number;
    worked_h: number;
    open_weeks: { week_start: string; open_h: number }[];
    until?: string | null;
    over_weeks?: { week_start: string; over_h: number }[];
  };
  einsatz_questions: EinsatzQuestion[];
  totals: Figures;
  days: DayView[];
  planned?: Planned[];
  booking?: Booking;
  pending_breaks: PendingBreak[];
  question: OpenQuestion | null;
  gaps?: OpenGap[];
}
export interface Overlap {
  kind: "work" | "einsatz";
  date: string;
  start_time: string;
  end_time: string | null;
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
    target?: undefined,
    notifyOnError?: boolean,
  ): Promise<unknown>;
}
export interface Figures {
  worked_h: number;
  credit_h: number;
  estimated_h?: number;
  target_h: number;
}
export interface SummaryData extends Current {
  running_since: string | null;
  today: Figures;
  week: Figures;
}
export interface DetectionData {
  verdict: "arbeit" | "pc_aktiv" | "unbekannt" | "keine_arbeit";
  reasons: string[];
  signals: Record<string, boolean | null>;
  power_w: number | null;
  baseline_w: number | null;
  paused: boolean;
}
