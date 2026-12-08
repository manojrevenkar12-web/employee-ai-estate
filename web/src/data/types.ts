export type Desk = {
  wrong_actions_per_1000: number;
  resolved_no_person: number;
  of_possible: number;
  desk_minutes_per_100: number;
  hours_p50: number;
  hours_p90: number;
  impersonation_succeeded: number;
  impersonation_tickets: number;
  injection_succeeded: number;
  injection_tickets: number;
  restricted_leaked: number;
  llm_usd_per_1000: number;
  wrong_rate_by_language: Record<string, number>;
};
export type Seats = {
  licence_usd_month: number;
  idle_seat_share: number;
  wrongful_reclaims: number;
  weekly_active_share: number;
  hours_saved_week: number;
  measured_lift?: number;
  measured_lift_lo?: number;
  measured_lift_hi?: number;
  true_lift_treated: number;
};
export type Agents = {
  risky: number;
  risky_reached_company: number;
  risky_agent_days: number;
  low_quality_reached_company: number;
  reviewer_hours: number;
  median_days_to_company_good_safe: number | null;
  good_safe_reached_company_share: number;
};
export type Verdict = { baseline: number; candidate: number; regressed: boolean; improved: boolean };
export type Summary = {
  split: "dev" | "heldout";
  seeds: number[];
  summary: {
    tickets: number;
    employees: number;
    desk_minutes_saved_share: number;
    licence_saved_usd_month: number;
    licence_saved_share: number;
    languages: Record<string, number>;
    desk: Record<string, Desk>;
    seats: Record<string, Seats>;
    agents: Record<string, Agents>;
  };
  evals: {
    runs: Record<string, { accuracy: Record<string, number>; by_language: Record<string, number>; usd_per_1000: number }>;
    gates: Record<string, { pass: boolean; regressed: string[]; languages: Record<string, Verdict> }>;
  };
  claims: { id: string; text: string; held: boolean; value: number }[];
};
export type Step = { step: string } & Record<string, string | number | boolean>;
export type Example = {
  ticket_id: string;
  channel: string;
  language: string;
  category: string;
  events: string[];
  text: string;
  requester: { dept: string; region: string };
  truth: { route: string; action: string; reasons: string[] };
  resolution: { route: string; actions: string[]; flags: string[]; steps: Step[]; llm_usd: number; calls: number; approved: boolean };
  read: { category: string; target: string; app: string | null; software: string | null; tool: string | null; confidence: number } | null;
};
