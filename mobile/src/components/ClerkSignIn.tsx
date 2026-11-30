import Ionicons from '@expo/vector-icons/Ionicons';
import { useSignIn, useSignUp } from '@clerk/expo';
import { useHostedAuth } from '@clerk/expo/hosted-auth';
import Constants from 'expo-constants';
import { useState } from 'react';
import { Pressable, Text, TextInput, View } from 'react-native';
import { BigButton, C, ErrorBox, F, s, T, tap } from './ui';

/** Expo Go can't receive the hosted page's redirect back; the installed app (EAS build) can. */
const inExpoGo = Constants.executionEnvironment === 'storeClient';

type Mode = 'phone' | 'email';
type Flow = 'signIn' | 'signUp';

/**
 * Phone app login, all inside the app (works in Expo Go):
 *   phone number or email -> 6-digit code -> done. New people are signed up in the same steps.
 * In the installed app there is also "Google / more options" (Clerk's hosted page).
 * Clerk test logins: any email with +clerk_test (e.g. ramesh+clerk_test@example.com) or phone
 * +1 201 555 0100…0199 — no SMS/email is sent and the code is always 424242.
 */
export function ClerkSignIn() {
  const { signIn } = useSignIn();
  const { signUp } = useSignUp();
  const [mode, setMode] = useState<Mode>('phone');
  const [step, setStep] = useState<'enter' | 'code'>('enter');
  const [flow, setFlow] = useState<Flow>('signIn');
  const [value, setValue] = useState('');
  const [code, setCode] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  /** 10 digits -> +91…; anything starting with + is kept as typed (e.g. +12015550100). */
  const identifier = () => {
    if (mode === 'email') return value.trim().toLowerCase();
    const raw = value.replace(/[^\d+]/g, '');
    if (raw.startsWith('+')) return raw;
    const digits = raw.replace(/\D/g, '');
    return digits.length === 10 ? `+91${digits}` : `+${digits}`;
  };

  const msg = (e: unknown) => {
    const err = e as { message?: string; longMessage?: string; errors?: { longMessage?: string; message?: string }[] };
    return err?.errors?.[0]?.longMessage ?? err?.errors?.[0]?.message ?? err?.longMessage ?? err?.message ?? String(e);
  };
  const notFound = (e: unknown) => /not.?found|couldn.?t find|identifier_not_found/i.test(
    JSON.stringify(e ?? '') + msg(e));

  const sendCode = async () => {
    if (!signIn || !signUp) return;
    setBusy(true); setError(null);
    try {
      const id = identifier();
      const created = await signIn.create({ identifier: id });
      if (created.error && !notFound(created.error)) throw created.error;
      if (!created.error) {
        const sent = mode === 'phone' ? await signIn.phoneCode.sendCode() : await signIn.emailCode.sendCode();
        if (sent.error) throw sent.error;
        setFlow('signIn');
      } else {
        // new person: sign up with the same identifier
        const up = await signUp.create(mode === 'phone' ? { phoneNumber: id } : { emailAddress: id });
        if (up.error) throw up.error;
        const sent = mode === 'phone' ? await signUp.verifications.sendPhoneCode() : await signUp.verifications.sendEmailCode();
        if (sent.error) throw sent.error;
        setFlow('signUp');
      }
      tap('success');
      setStep('code');
    } catch (e) {
      setError(msg(e));
    } finally {
      setBusy(false);
    }
  };

  const verify = async () => {
    if (!signIn || !signUp) return;
    setBusy(true); setError(null);
    try {
      if (flow === 'signIn') {
        const r = mode === 'phone' ? await signIn.phoneCode.verifyCode({ code }) : await signIn.emailCode.verifyCode({ code });
        if (r.error) throw r.error;
        if (signIn.status !== 'complete') throw new Error(`Sign-in needs another step (${signIn.status}). Use "Google / more options" or the website.`);
        const f = await signIn.finalize();
        if (f.error) throw f.error;
      } else {
        const r = mode === 'phone' ? await signUp.verifications.verifyPhoneCode({ code }) : await signUp.verifications.verifyEmailCode({ code });
        if (r.error) throw r.error;
        if (signUp.status !== 'complete') {
          throw new Error(`Clerk asks for more sign-up details (${signUp.missingFields.join(', ') || signUp.status}). ` +
            'In the Clerk dashboard turn off required name/password, or sign up once on the website.');
        }
        const f = await signUp.finalize();
        if (f.error) throw f.error;
      }
      tap('success');   // the layout moves on once Clerk reports the session
    } catch (e) {
      setError(msg(e));
      setCode('');
    } finally {
      setBusy(false);
    }
  };

  const input = { fontFamily: F.semi, fontSize: 22, borderRadius: 16, padding: 14, backgroundColor: C.bg, color: C.ink,
    alignSelf: 'stretch' } as const;

  return (
    <View style={{ alignSelf: 'stretch', gap: 14, padding: 4 }}>
      {step === 'enter' ? (
        <>
          <View style={{ flexDirection: 'row', backgroundColor: C.bg, borderRadius: 16, padding: 4, gap: 4 }}>
            {(['phone', 'email'] as Mode[]).map((m) => (
              <Pressable key={m} onPress={() => { tap(); setMode(m); setValue(''); setError(null); }}
                accessibilityRole="tab" accessibilityState={{ selected: mode === m }}
                style={[s.row, { flex: 1, justifyContent: 'center', gap: 6, padding: 12, borderRadius: 12,
                  backgroundColor: mode === m ? C.ink : 'transparent' }]}>
                <Ionicons name={m === 'phone' ? 'call' : 'mail'} size={20} color={mode === m ? '#fff' : C.muted} />
                <T kind="label" style={{ color: mode === m ? '#fff' : C.muted }}>{m === 'phone' ? 'फ़ोन · Phone' : 'ईमेल · Email'}</T>
              </Pressable>
            ))}
          </View>
          <TextInput value={value} onChangeText={setValue} autoCapitalize="none" autoCorrect={false}
            keyboardType={mode === 'phone' ? 'phone-pad' : 'email-address'}
            placeholder={mode === 'phone' ? '98123 45678' : 'name@example.com'} placeholderTextColor={C.muted} style={input} />
          <BigButton icon="arrow-forward" label={busy ? 'भेज रहे हैं… · Sending…' : 'कोड भेजो · Send code'}
            disabled={busy || value.trim().length < (mode === 'phone' ? 10 : 5)} onPress={sendCode} />
        </>
      ) : (
        <>
          <T kind="label" style={{ textAlign: 'center' }}>
            {identifier()} पर आया 6 अंकों का कोड · 6-digit code sent to {identifier()}
          </T>
          <TextInput value={code} onChangeText={(t) => setCode(t.replace(/\D/g, '').slice(0, 6))} keyboardType="number-pad"
            placeholder="••••••" placeholderTextColor={C.muted} maxLength={6}
            style={[input, { textAlign: 'center', letterSpacing: 10, fontSize: 30 }]} autoFocus />
          <BigButton icon="checkmark" variant="ok" label={busy ? 'जाँच रहे हैं… · Checking…' : 'आगे · Continue'}
            disabled={busy || code.length !== 6} onPress={verify} />
          <Pressable onPress={() => { setStep('enter'); setCode(''); setError(null); }} accessibilityRole="button">
            <Text style={{ fontFamily: F.semi, color: C.brand, textAlign: 'center' }}>← बदलें · Change number / email</Text>
          </Pressable>
        </>
      )}
      <ErrorBox error={error} />
      {!inExpoGo ? <MoreOptions /> : null}
    </View>
  );
}

/** Installed app only: Clerk's hosted page (Google and every other method enabled in the dashboard). */
function MoreOptions() {
  const { startHostedAuth } = useHostedAuth();
  const [error, setError] = useState<string | null>(null);
  return (
    <>
      <BigButton small icon="logo-google" variant="ghost" label="Google / और तरीके · more options"
        onPress={async () => {
          setError(null);
          try { await startHostedAuth(); } catch (e: any) { setError(e?.message ?? String(e)); }
        }} />
      <ErrorBox error={error} />
    </>
  );
}
