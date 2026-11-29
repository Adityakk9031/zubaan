export type Lang = 'hi' | 'od' | 'bn' | 'en';
export type Role = 'worker' | 'thekedar' | 'employer' | 'helper';

export interface Party {
  id: number;
  name: string;
  role: Role;
  phone: string | null;
  language: Lang;
  aadhaar_last4?: string | null;
}

/** Every spoken reply from the backend. `url` is relative to the API base. */
export interface Speech {
  text: string;
  language: Lang;
  url: string;
}

export interface Mismatch {
  field: string;
  worker_said: string | number | null;
  other_said: string | number | null;
}

export interface Balance {
  days_worked: number;
  days_confirmed: number;
  days_unconfirmed: number;
  leave_days: number;
  earned: number | null;
  advance_total: number;
  advance_cut: number;
  advance_remaining: number;
  paid: number;
  due: number | null;
  due_confirmed_only: number | null;
  extra_leave_days: number;
  leave_deduction: number;
}

export interface Deal {
  id: number;
  mode: 'site' | 'ghar';
  worker_id: number;
  other_id: number;
  worker: Party;
  other: Party;
  rate: number | null;
  rate_unit: 'day' | 'week' | 'month' | 'piece' | null;
  days: number | null;
  payday: string | null;
  advance: number | null;
  advance_cut_per_day: number | null;
  site: string | null;
  work_type: string | null;
  leave_allowed_per_month: number | null;
  state: string;
  status: 'draft' | 'sealed';
  seal_hash: string | null;
  seal_code: string | null;
  complete: boolean;
  pending: { missing_fields: string[]; mismatches: Mismatch[] } | null;
  accepted: Record<string, boolean>;
  notice_given: Record<string, boolean>;
  balance?: Balance;
  /** entries the logged-in person still has to confirm (login on only) */
  needs_my_ok?: number;
  created_at: string;
}

export interface Prompt {
  type: 'ask' | 'mismatch' | 'min_wage' | 'readback';
  field: string | null;
  party_id: number;
  speech: Speech;
}

export interface LedgerEntry {
  id: number;
  deal_id: number;
  type: 'work_day' | 'payment' | 'advance' | 'leave';
  amount: number | null;
  date: string;
  confirmed_by_other: boolean;
  logged_by: number | null;
  created_at: string;
}

export interface HisabReply {
  command: { intent: string; amount: number | null; when: string | null };
  entry: LedgerEntry | null;
  outcome: 'logged' | 'confirmed' | 'already' | null;
  reply: string;
  transcript?: string;
  balance: Balance;
  speech: Speech;
}

export interface Recording {
  id: number;
  party_id: number;
  kind: 'deal' | 'consent' | 'answer' | 'log';
  purpose: 'notice' | 'accept' | null;
  transcript: string | null;
  language: Lang | null;
  created_at: string;
  url: string;
  party?: Party;
}

export interface BocwProgress {
  worker: Party;
  days: number;
  target: number;
  eligible: boolean;
  first: string | null;
  last: string | null;
  deals: { deal_id: number; other: string; site: string | null; work_type: string | null; days: number; first: string; last: string; seal_code: string | null }[];
  speech: Speech;
  /** signed links (open without the login header) */
  links: { certificate: string; preview: string };
}

export interface ProofInfo {
  deal: Deal;
  verify: { sealed: boolean; valid: boolean; seal_code?: string };
  consent_clips: Recording[];
  recordings: Recording[];
  balance: Balance;
  labourline: { label: string; tel: string };
  /** signed links (open without the login header) */
  links: { zip: string; summary: string };
}

export interface CheckResult {
  name: string;
  ok: boolean;
  ms: number;
  error?: string;
  hint?: string | null;
  [detail: string]: unknown;
}

export interface DeepCheck {
  ok: boolean;
  at: string;
  checks: CheckResult[];
}
