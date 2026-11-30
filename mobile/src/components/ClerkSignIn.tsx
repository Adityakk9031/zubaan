import { useHostedAuth } from '@clerk/expo/hosted-auth';
import { useState } from 'react';
import { BigButton, ErrorBox } from './ui';

/**
 * Phone app (APK / dev build): opens Clerk's hosted sign-in page in the in-app browser.
 * Same methods as the dashboard (phone, email, Google); the session is activated on return.
 */
export function ClerkSignIn() {
  const { startHostedAuth } = useHostedAuth();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const go = async () => {
    setBusy(true);
    setError(null);
    try {
      await startHostedAuth();
    } catch (e: any) {
      setError(e?.message ?? String(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      <BigButton icon="log-in" label={busy ? 'खुल रहा है… · Opening…' : 'लॉगिन करें · Log in'} onPress={go} disabled={busy} />
      <ErrorBox error={error} />
    </>
  );
}
