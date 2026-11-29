import Ionicons from '@expo/vector-icons/Ionicons';
import { useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { BigButton, C, Card, ErrorBox, F, Hero, s, Screen, T, tap } from '../components/ui';
import { supabase, toE164 } from '../lib/supabase';

/** Phone number + 6-digit SMS code (Supabase Auth). Digits only, big keys, no reading needed. */
export default function Login() {
  const [step, setStep] = useState<'phone' | 'code'>('phone');
  const [phone, setPhone] = useState('');
  const [code, setCode] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const value = step === 'phone' ? phone : code;
  const max = step === 'phone' ? 10 : 6;
  const setValue = step === 'phone' ? setPhone : setCode;

  const sendCode = async () => {
    setBusy(true); setError(null);
    const { error: e } = await supabase!.auth.signInWithOtp({ phone: toE164(phone) });
    setBusy(false);
    if (e) { setError(e.message); return; }
    tap('success');
    setStep('code');
  };

  const verify = async () => {
    setBusy(true); setError(null);
    const { error: e } = await supabase!.auth.verifyOtp({ phone: toE164(phone), token: code, type: 'sms' });
    setBusy(false);
    if (e) { setError('कोड गलत है · Wrong code. ' + e.message); setCode(''); return; }
    tap('success');   // the layout moves on by itself once the session exists
  };

  const press = (k: string) => {
    tap();
    if (k === '⌫') setValue((x) => x.slice(0, -1));
    else if (value.length < max) setValue((x) => x + k);
  };

  const ready = value.length === max;
  const shown = step === 'phone'
    ? `+91 ${phone.slice(0, 5)}${phone.length > 5 ? ' ' : ''}${phone.slice(5)}`
    : code.padEnd(6, '•').split('').join(' ');

  return (
    <SafeAreaView style={s.screen} edges={['top']}>
      <Screen>
        <Hero>
          <T kind="h1" style={{ color: '#fff' }}>ज़ुबान</T>
          <T kind="label" style={{ color: '#FFE8D6' }}>
            {step === 'phone' ? 'अपना मोबाइल नंबर डालिए · Enter your mobile number' : 'SMS में आया 6 अंकों का कोड · 6-digit code from SMS'}
          </T>
        </Hero>

        <Card style={{ alignItems: 'center' }}>
          <View style={[s.row, { gap: 10 }]}>
            <Ionicons name={step === 'phone' ? 'call' : 'chatbubble-ellipses'} size={30} color={C.brand} />
            <Text style={{ fontFamily: F.display, fontSize: 34, lineHeight: 44, color: value ? C.ink : C.muted, letterSpacing: 1 }}>
              {shown}
            </Text>
          </View>
          {step === 'code' ? (
            <Pressable onPress={() => { setStep('phone'); setCode(''); }} accessibilityRole="button">
              <T kind="small" style={{ color: C.brand }}>+91 {phone} · नंबर बदलें / change number</T>
            </Pressable>
          ) : null}
        </Card>

        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 10, justifyContent: 'center' }}>
          {['1', '2', '3', '4', '5', '6', '7', '8', '9', '', '0', '⌫'].map((k, i) => k ? (
            <Pressable key={k} onPress={() => press(k)} accessibilityLabel={k === '⌫' ? 'Delete' : k}
              style={({ pressed }) => [{ width: '30%', height: 68, borderRadius: 18, backgroundColor: C.card,
                alignItems: 'center', justifyContent: 'center' }, pressed && { opacity: 0.7 }]}>
              <Text style={{ fontFamily: F.bold, fontSize: 30, lineHeight: 38, color: C.ink }}>{k}</Text>
            </Pressable>
          ) : <View key={`gap${i}`} style={{ width: '30%' }} />)}
        </View>

        <ErrorBox error={error} />
        {step === 'phone' ? (
          <BigButton icon="arrow-forward" label={busy ? 'भेज रहे हैं… · Sending…' : 'कोड भेजो · Send code'}
            disabled={!ready || busy} onPress={sendCode} />
        ) : (
          <>
            <BigButton icon="checkmark" variant="ok" label={busy ? 'जाँच रहे हैं… · Checking…' : 'आगे · Continue'}
              disabled={!ready || busy} onPress={verify} />
            <BigButton small icon="refresh" variant="ghost" label="कोड फिर भेजो · Resend code" disabled={busy} onPress={sendCode} />
          </>
        )}
      </Screen>
    </SafeAreaView>
  );
}
