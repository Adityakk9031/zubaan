import { ClerkProvider, useAuth as useClerkAuth } from '@clerk/expo';
import { tokenCache } from '@clerk/expo/token-cache';
import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { Platform } from 'react-native';
import { api } from './api';
import { CLERK_PUBLISHABLE_KEY, loginEnabled, setTokenGetter } from './clerk';
import type { Party } from './types';

export type Account = { name?: string | null; phones?: string[]; emails?: string[] };

type AuthState = {
  /** true when Clerk is configured (EXPO_PUBLIC_CLERK_PUBLISHABLE_KEY set) */
  enabled: boolean;
  /** Clerk finished loading and /me answered */
  ready: boolean;
  signedIn: boolean;
  /** the thekedar / mazdoor / employer linked to this login; null until they register */
  party: Party | null;
  /** what Clerk knows about the login (verified phone / email / name) */
  account: Account | null;
  refresh: () => Promise<void>;
  signOut: () => Promise<void>;
};

const OPEN: AuthState = {
  enabled: false, ready: true, signedIn: false, party: null, account: null,
  refresh: async () => {}, signOut: async () => {},
};
const Ctx = createContext<AuthState>(OPEN);
export const useAuth = () => useContext(Ctx);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  if (!loginEnabled) return <Ctx.Provider value={OPEN}>{children}</Ctx.Provider>;
  return (
    // on the web Clerk keeps the session itself; on phones it is stored in the secure store
    <ClerkProvider publishableKey={CLERK_PUBLISHABLE_KEY} tokenCache={Platform.OS === 'web' ? undefined : tokenCache}>
      <WithClerk>{children}</WithClerk>
    </ClerkProvider>
  );
}

function WithClerk({ children }: { children: React.ReactNode }) {
  const { isLoaded, isSignedIn, getToken, signOut: clerkSignOut } = useClerkAuth();
  const [party, setParty] = useState<Party | null>(null);
  const [account, setAccount] = useState<Account | null>(null);
  const [meLoaded, setMeLoaded] = useState(false);

  useEffect(() => {
    setTokenGetter(isSignedIn ? () => getToken() : null);
  }, [isSignedIn, getToken]);

  const refresh = useCallback(async () => {
    try {
      const me = isSignedIn ? await api.me() : await Promise.resolve({ party: null, account: null });
      setParty(me.party);
      setAccount(me.account ?? null);
    } catch {
      setParty(null);   // server asleep/down: the System check screen explains
    } finally {
      setMeLoaded(true);
    }
  }, [isSignedIn]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- loads /me; state is set after the request
    if (isLoaded) void refresh();
  }, [isLoaded, isSignedIn, refresh]);

  const signOut = useCallback(async () => {
    await clerkSignOut();
    setParty(null);
    setAccount(null);
  }, [clerkSignOut]);

  return (
    <Ctx.Provider value={{
      enabled: true, ready: isLoaded && meLoaded, signedIn: !!isSignedIn, party, account, refresh, signOut,
    }}>
      {children}
    </Ctx.Provider>
  );
}
