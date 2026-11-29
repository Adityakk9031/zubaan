import { useFocusEffect } from 'expo-router';
import { useCallback, useEffect, useRef } from 'react';

/**
 * Re-run `fn` every `ms` while this screen is focused, so a change made on the OTHER phone
 * (new deal sealed, money logged, day confirmed) shows up here without touching anything.
 */
export function usePolling(fn: () => unknown, ms = 5000) {
  const latest = useRef(fn);
  useEffect(() => { latest.current = fn; }, [fn]);
  useFocusEffect(useCallback(() => {
    const id = setInterval(() => { void latest.current(); }, ms);
    return () => clearInterval(id);
  }, [ms]));
}
