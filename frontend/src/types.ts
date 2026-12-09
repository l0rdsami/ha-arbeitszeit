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
  breaks: BreakView[];
}

export interface DayView {
  date: string;
  target_h: number;
  worked_h: number;
  einsatz_credit_h: number;
  booked_h: number | null;
  diff_h: number | null;
  absence: string | null;
  sessions: SessionView[];
}

export interface OpenReview {
  id: string;
  start: string;
  end: string | null;
  text: string;
  date: string;
  start_time: string;
  end_date: string;
  end_time: string;
}

export interface PendingBreak {
  id: string;
  session_id: string;
  date: string;
  start_time: string;
  end_time: string;
}

export interface WeekData {
  week_start: string;
  week_end: string;
  today: string;
  totals: {
    worked_h: number;
    credit_h: number;
    target_h: number;
    delta_h: number;
  };
  days: DayView[];
  open_reviews: OpenReview[];
  pending_breaks: PendingBreak[];
  detection_mode: "shadow" | "live" | null;
  forms: Record<string, string>;
}

/** The part of Home Assistant's `hass` object the panel uses. */
export interface Hass {
  config?: { time_zone?: string };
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

/** `arbeitszeit/summary` */
export interface SummaryData {
  status: "inaktiv" | "arbeitet" | "weg" | "nachfrage" | "einsatz";
  running_since: string | null;
  today: Figures;
  week: Figures;
  balance_h: number;
  balance_incl_today_h: number;
}

/** `arbeitszeit/detection` */
export interface DetectionData {
  verdict: "arbeit" | "pc_aktiv" | "unbekannt" | "keine_arbeit";
  mode: "shadow" | "live";
  reasons: string[];
  signals: Record<string, boolean | null>;
  power_w: number | null;
  baseline_w: number | null;
}
