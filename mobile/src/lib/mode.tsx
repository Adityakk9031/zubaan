import { createContext, useContext, useState } from 'react';

/** Ghar mode = household work (maid/cook). Same engine; the full monthly-salary flow lands on Day 3. */
export type Mode = 'site' | 'ghar';

const ModeCtx = createContext<{ mode: Mode; setMode: (m: Mode) => void }>({ mode: 'site', setMode: () => {} });

export const useMode = () => useContext(ModeCtx);

export function ModeProvider({ children }: { children: React.ReactNode }) {
  const [mode, setMode] = useState<Mode>('site');
  return <ModeCtx.Provider value={{ mode, setMode }}>{children}</ModeCtx.Provider>;
}
