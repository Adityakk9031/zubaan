import type { Lang, Role } from './types';

export const rupees = (n: number | null | undefined) =>
  n == null ? '—' : `₹${n.toLocaleString('en-IN')}`;

export const LANG_LABEL: Record<Lang, string> = { hi: 'हिंदी', od: 'ଓଡ଼ିଆ', bn: 'বাংলা', en: 'English' };

export const ROLE_LABEL: Record<Role, string> = {
  worker: 'मज़दूर · Worker',
  thekedar: 'ठेकेदार · Thekedar',
  employer: 'मालिक · Employer',
  helper: 'हेल्पर · Helper',
};

export const UNIT_LABEL: Record<string, string> = { day: '/ दिन', week: '/ हफ़्ता', month: '/ महीना', piece: '/ नग' };

const DAYS: Record<string, string> = {
  monday: 'सोमवार · Mon', tuesday: 'मंगलवार · Tue', wednesday: 'बुधवार · Wed', thursday: 'गुरुवार · Thu',
  friday: 'शुक्रवार · Fri', saturday: 'शनिवार · Sat', sunday: 'रविवार · Sun',
  daily: 'रोज़ · Daily', weekly: 'हर हफ़्ते · Weekly', monthly: 'हर महीने · Monthly', end_of_work: 'काम के बाद · End',
};
export const payday = (p: string | null) => (p ? DAYS[p] ?? p : '—');

/** Icon (Ionicons name) and short label for each term field. */
export const FIELD: Record<string, { icon: string; label: string }> = {
  rate: { icon: 'cash', label: 'मज़दूरी · Wage' },
  rate_unit: { icon: 'time', label: 'हिसाब · Per' },
  days: { icon: 'calendar', label: 'दिन · Days' },
  payday: { icon: 'today', label: 'पैसे का दिन · Payday' },
  advance: { icon: 'wallet', label: 'पेशगी · Advance' },
  advance_cut_per_day: { icon: 'remove-circle', label: 'रोज़ कटौती · Cut/day' },
  site: { icon: 'location', label: 'जगह · Site' },
  work_type: { icon: 'hammer', label: 'काम · Work' },
  leave_allowed_per_month: { icon: 'bed', label: 'छुट्टी / महीना · Leave / month' },
};

export const fieldValue = (field: string, v: string | number | null | undefined) => {
  if (v == null) return '—';
  if (field === 'rate' || field === 'advance' || field === 'advance_cut_per_day') return rupees(Number(v));
  if (field === 'days' || field === 'leave_allowed_per_month') return `${v} दिन`;
  if (field === 'payday') return payday(String(v));
  if (field === 'rate_unit') return UNIT_LABEL[String(v)] ?? String(v);
  if (field === 'work_type') return workLabel(String(v));
  return String(v);
};

export const shortDate = (iso: string) => {
  const d = new Date(iso);
  return `${d.getDate()}/${d.getMonth() + 1}`;
};

const WORK: Record<string, string> = {
  masonry: 'चिनाई', helper: 'हेल्पर', painting: 'पेंट', digging: 'मिट्टी का काम', carpentry: 'बढ़ई',
  plumbing: 'प्लंबिंग', electrical: 'बिजली', cooking: 'खाना बनाना', cleaning: 'साफ़-सफ़ाई', 'household help': 'घर का काम',
};
export const workLabel = (w: string | null | undefined) => (w ? (WORK[w.toLowerCase()] ? `${WORK[w.toLowerCase()]} · ${w}` : w) : '—');

export const fullDate = (iso: string) =>
  new Date(iso).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' });

/** What's due, never as a negative number: "₹1,200", or "₹100 ज़्यादा मिले" when paid more than earned. */
export const dueText = (due: number | null | undefined) =>
  due == null ? '—' : due < 0 ? `${rupees(-due)} ज़्यादा मिले · paid extra` : rupees(due);
