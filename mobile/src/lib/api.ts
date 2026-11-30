import { Platform } from 'react-native';
import { accessToken } from './clerk';
import type { Balance, DeepCheck, BocwProgress, Deal, HisabReply, LedgerEntry, Party, Prompt, ProofInfo, Speech } from './types';

/**
 * Backend address. Set EXPO_PUBLIC_API_URL in mobile/.env, e.g.
 *   iOS simulator / web:   http://localhost:8000
 *   Android emulator:      http://10.0.2.2:8000
 *   Real phone:            http://<your laptop's LAN IP>:8000
 */
export const API_URL = (process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:8000').replace(/\/$/, '');

export const mediaUrl = (path: string) => (path.startsWith('http') ? path : `${API_URL}${path}`);

export class ApiError extends Error {
  constructor(message: string, public status: number) {
    super(message);
  }
}

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const token = await accessToken();
  const headers = new Headers(init?.headers);
  if (token) headers.set('Authorization', `Bearer ${token}`);
  const res = await fetch(`${API_URL}${path}`, { ...init, headers });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(body?.detail ? String(body.detail) : `HTTP ${res.status}`, res.status);
  return body as T;
}

const json = (method: string, data: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(data),
});

/** Build multipart form data with an audio file from a recorder uri (native file:// or web blob:). */
async function audioForm(uri: string, fields: Record<string, string | number | undefined>) {
  const form = new FormData();
  for (const [k, v] of Object.entries(fields)) if (v !== undefined) form.append(k, String(v));
  if (Platform.OS === 'web') {
    const blob = await (await fetch(uri)).blob();
    const ext = blob.type.includes('webm') ? 'webm' : blob.type.includes('ogg') ? 'ogg' : 'm4a';
    form.append('file', blob, `clip.${ext}`);
  } else {
    const ext = uri.split('.').pop() || 'm4a';
    form.append('file', { uri, name: `clip.${ext}`, type: `audio/${ext === 'm4a' ? 'mp4' : ext}` } as any);
  }
  return form;
}

export const api = {
  health: () => req<{ ok: boolean; mock: boolean; auth: string; startup_error: string | null; keepalive: string | null }>('/health'),
  me: () => req<{ auth: string; user_id: string | null; account: { name?: string | null; phones?: string[]; emails?: string[] } | null; party: Party | null }>('/me'),
  registerMe: (p: { name: string; role: Party['role']; language: Party['language']; phone?: string | null; aadhaar_last4?: string | null }) =>
    req<Party>('/me', json('POST', p)),
  deepCheck: (token: string) => req<DeepCheck>(`/health/deep?token=${encodeURIComponent(token)}`),
  parties: () => req<Party[]>('/parties'),
  createParty: (p: Omit<Party, 'id'>) => req<Party>('/parties', json('POST', p)),

  deals: () => req<Deal[]>('/deals'),
  deal: (id: number) => req<Deal & { recordings: unknown[] }>(`/deals/${id}`),
  createDeal: (worker_id: number, other_id: number, mode: 'site' | 'ghar') =>
    req<Deal>('/deals', json('POST', { worker_id, other_id, mode })),

  notice: (dealId: number, partyId: number) => req<Speech>(`/deals/${dealId}/notice?party_id=${partyId}`),
  readback: (dealId: number, partyId: number) => req<Speech>(`/deals/${dealId}/readback?party_id=${partyId}`),

  async upload(
    dealId: number,
    uri: string,
    f: { party_id: number; kind: 'deal' | 'consent' | 'answer'; purpose?: 'notice' | 'accept'; field?: string },
  ) {
    const body = await audioForm(uri, f);
    return req<{
      recording: { transcript: string };
      ok?: boolean;
      speech?: Speech | null;
      ready_to_seal?: boolean;
      understood?: boolean;
      deal?: Deal;
      prompts?: Prompt[];
    }>(`/deals/${dealId}/recordings`, { method: 'POST', body });
  },

  extract: (dealId: number) => req<{ deal: Deal; prompts: Prompt[] }>(`/deals/${dealId}/extract`, { method: 'POST' }),
  prompts: (dealId: number) => req<Prompt[]>(`/deals/${dealId}/prompts`),
  settle: (dealId: number, field: string, value: string | number | null, skip = false) =>
    req<{ deal: Deal; prompts: Prompt[] }>(`/deals/${dealId}/settle`, json('POST', { field, value, skip })),
  seal: (dealId: number) =>
    req<{ deal: Deal; seal_code: string; speech: Record<string, Speech> }>(`/deals/${dealId}/seal`, { method: 'POST' }),
  verify: (dealId: number) => req<{ sealed: boolean; valid: boolean }>(`/deals/${dealId}/verify`),

  hisab: (dealId: number, partyId: number) =>
    req<{ balance: Balance; entries: LedgerEntry[]; speech: Speech }>(`/deals/${dealId}/hisab?party_id=${partyId}`),
  async hisabVoice(dealId: number, partyId: number, uri: string) {
    const body = await audioForm(uri, { party_id: partyId });
    return req<HisabReply>(`/deals/${dealId}/hisab/voice`, { method: 'POST', body });
  },
  hisabTap: (dealId: number, partyId: number, type: string, amount?: number) =>
    req<HisabReply>(`/deals/${dealId}/hisab`, json('POST', { party_id: partyId, type, amount })),
  bocw: (partyId: number) => req<BocwProgress>(`/parties/${partyId}/bocw`),
  proof: (dealId: number) => req<ProofInfo>(`/deals/${dealId}/proof`),

  confirm: (entryId: number, partyId: number) =>
    req<{ entry: LedgerEntry; speech: Speech }>(`/ledger/${entryId}/confirm`, json('POST', { party_id: partyId })),
};
