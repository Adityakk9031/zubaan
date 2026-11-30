import Ionicons from '@expo/vector-icons/Ionicons';
import { useState } from 'react';
import { Pressable, TextInput, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { BigButton, C, Card, ErrorBox, F, Hero, s, Screen, SectionTitle, T, tap, type IconName } from '../components/ui';
import { api } from '../lib/api';
import { useAuth } from '../lib/auth';
import { LANG_LABEL } from '../lib/format';
import type { Lang, Party } from '../lib/types';

const ROLES: { role: Party['role']; icon: IconName; label: string; color: string }[] = [
  { role: 'worker', icon: 'construct', label: 'मैं काम करता/करती हूँ · I am a worker', color: C.worker },
  { role: 'thekedar', icon: 'briefcase', label: 'मैं ठेकेदार हूँ · I am a contractor', color: C.boss },
  { role: 'employer', icon: 'home', label: 'मैं घर का मालिक हूँ · I employ at home', color: C.boss },
];

/** First login only: who is this? (thekedar / mazdoor / employer). The mobile number links both sides. */
export default function Register() {
  const { account, refresh, signOut } = useAuth();
  const knownPhone = account?.phones?.[0] ?? '';
  const [name, setName] = useState(account?.name ?? '');
  const [phone, setPhone] = useState(knownPhone.replace(/^\+91/, ''));
  const [role, setRole] = useState<Party['role'] | null>(null);
  const [language, setLanguage] = useState<Lang>('hi');
  const [aadhaar, setAadhaar] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const save = async () => {
    setBusy(true); setError(null);
    try {
      await api.registerMe({ name: name.trim(), role: role!, language, phone: phone || null,
        aadhaar_last4: aadhaar.length === 4 ? aadhaar : null });
      tap('success');
      await refresh();      // the layout moves to Home once `party` exists
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const input = { fontFamily: F.body, fontSize: 20, borderRadius: 16, padding: 14, backgroundColor: C.bg, color: C.ink } as const;

  return (
    <SafeAreaView style={s.screen} edges={['top']}>
      <Screen>
        <Hero>
          <T kind="h1" style={{ color: '#fff' }}>नमस्ते!</T>
          <T kind="label" style={{ color: '#FFE8D6' }}>{knownPhone || account?.emails?.[0] || ''}</T>
        </Hero>

        <Card>
          <SectionTitle icon="person">आपका नाम · Your name</SectionTitle>
          <TextInput value={name} onChangeText={setName} placeholder="नाम · Name" placeholderTextColor={C.muted} style={input} />
        </Card>

        <Card>
          <SectionTitle icon="call">आपका मोबाइल नंबर · Your mobile number</SectionTitle>
          <TextInput value={phone} onChangeText={(t) => setPhone(t.replace(/[^\d+]/g, '').slice(0, 13))} keyboardType="phone-pad"
            placeholder="98123 45678" placeholderTextColor={C.muted} style={input} editable={!knownPhone} />
          <T kind="small">
            इसी नंबर से ठेकेदार/मज़दूर के सौदे आपके फ़ोन पर आएँगे · Deals the other side made with this number will appear here
          </T>
        </Card>

        <Card>
          <SectionTitle icon="people">आप कौन हैं? · Who are you?</SectionTitle>
          {ROLES.map((r) => (
            <Pressable key={r.role} onPress={() => { tap(); setRole(r.role); }} accessibilityRole="radio"
              accessibilityState={{ selected: role === r.role }}
              style={[s.row, { padding: 14, borderRadius: 18, borderWidth: 2, borderColor: role === r.role ? C.brand : C.line,
                backgroundColor: role === r.role ? C.brandSoft : C.card }]}>
              <Ionicons name={r.icon} size={28} color={r.color} />
              <T kind="label" style={{ flex: 1 }}>{r.label}</T>
              <Ionicons name={role === r.role ? 'checkmark-circle' : 'ellipse-outline'} size={28} color={role === r.role ? C.brand : C.line} />
            </Pressable>
          ))}
        </Card>

        <Card>
          <SectionTitle icon="language">आपकी भाषा · Your language</SectionTitle>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
            {(['hi', 'od', 'bn', 'en'] as Lang[]).map((l) => (
              <Pressable key={l} onPress={() => { tap(); setLanguage(l); }}
                style={{ paddingHorizontal: 18, paddingVertical: 12, borderRadius: 999, borderWidth: 2,
                  borderColor: language === l ? C.brand : C.line, backgroundColor: language === l ? C.brandSoft : C.card }}>
                <T kind="label">{LANG_LABEL[l]}</T>
              </Pressable>
            ))}
          </View>
        </Card>

        {role === 'worker' ? (
          <Card>
            <SectionTitle icon="card">आधार के आख़िरी 4 अंक · Aadhaar last 4 (optional)</SectionTitle>
            <TextInput value={aadhaar} onChangeText={(t) => setAadhaar(t.replace(/\D/g, '').slice(0, 4))} keyboardType="number-pad"
              maxLength={4} placeholder="1234" placeholderTextColor={C.muted} style={input} />
            <T kind="small">सिर्फ़ 4 अंक — पूरा आधार कभी नहीं · Only 4 digits, never the full number</T>
          </Card>
        ) : null}

        <ErrorBox error={error} />
        <BigButton icon="checkmark" variant="ok" label="शुरू करें · Start" disabled={!name.trim() || !role || phone.replace(/\D/g, '').length < 10 || busy} onPress={save} />
        <BigButton small icon="log-out" variant="ghost" label="दूसरा नंबर · Use another number" onPress={signOut} />
      </Screen>
    </SafeAreaView>
  );
}
