import type { Session } from '@supabase/supabase-js';
import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { api } from './api';
import { supabase } from './supabase';
import type { Party } from './types';

type AuthState = {
  /** true when login is configured (EXPO_PUBLIC_SUPABASE_* set) */
  enabled: boolean;
  /** finished loading the stored session + /me */
  ready: boolean;
  session: Session | null;
  /** the person for this phone number; null until they register */
  party: Party | null;
  refresh: () => Promise<void>;
  signOut: () => Promise<void>;
};

const Ctx = createContext<AuthState>({
  enabled: false, ready: true, session: null, party: null, refresh: async () => {}, signOut: async () => {},
});
export const useAuth = () => useContext(Ctx);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const enabled = !!supabase;
  const [session, setSession] = useState<Session | null>(null);
  const [party, setParty] = useState<Party | null>(null);
  const [ready, setReady] = useState(!enabled);

  const loadMe = useCallback(async (s: Session | null) => {
    if (!s) { setParty(null); return; }
    try {
      setParty((await api.me()).party);
    } catch {
      setParty(null);   // server down: screens show their own errors
    }
  }, []);

  useEffect(() => {
    if (!supabase) return;
    let alive = true;
    supabase.auth.getSession().then(async ({ data }) => {
      if (!alive) return;
      setSession(data.session);
      await loadMe(data.session);
      if (alive) setReady(true);
    });
    const { data: sub } = supabase.auth.onAuthStateChange((_event, s) => {
      setSession(s);
      void loadMe(s);
    });
    return () => { alive = false; sub.subscription.unsubscribe(); };
  }, [loadMe]);

  const refresh = useCallback(async () => { await loadMe(session); }, [loadMe, session]);
  const signOut = useCallback(async () => {
    await supabase?.auth.signOut();
    setSession(null);
    setParty(null);
  }, []);

  return <Ctx.Provider value={{ enabled, ready, session, party, refresh, signOut }}>{children}</Ctx.Provider>;
}
