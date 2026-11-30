/** Clerk login. Set EXPO_PUBLIC_CLERK_PUBLISHABLE_KEY (pk_test_… / pk_live_…); empty = app runs without login. */
export const CLERK_PUBLISHABLE_KEY = (process.env.EXPO_PUBLIC_CLERK_PUBLISHABLE_KEY ?? '').trim();
export const loginEnabled = CLERK_PUBLISHABLE_KEY.startsWith('pk_');

// The API client (lib/api.ts) is plain code, not a component, so the Clerk provider hands it a token getter.
let tokenGetter: (() => Promise<string | null>) | null = null;
export function setTokenGetter(fn: (() => Promise<string | null>) | null) {
  tokenGetter = fn;
}

export async function accessToken(): Promise<string | null> {
  if (!tokenGetter) return null;
  try {
    return await tokenGetter();
  } catch {
    return null;
  }
}
