import Ionicons from '@expo/vector-icons/Ionicons';
import { router, useFocusEffect } from 'expo-router';
import { useCallback, useState } from 'react';
import { Pressable, RefreshControl, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import {
  Avatar, BigButton, C, Card, Empty, ErrorBox, Hero, Loading, Pill, ProgressBar, Screen, SpeakButton, s, T, tap,
} from '../components/ui';
import { api } from '../lib/api';
import { speak } from '../lib/audio';
import { rupees, UNIT_LABEL, workLabel } from '../lib/format';
import { useAuth } from '../lib/auth';
import { useMode } from '../lib/mode';
import { usePolling } from '../lib/usePolling';
import type { BocwProgress, Deal } from '../lib/types';

export default function Home() {
  const { mode, setMode } = useMode();
  const { party: me } = useAuth();
  const [deals, setDeals] = useState<Deal[] | null>(null);
  const [bocw, setBocw] = useState<BocwProgress[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [mock, setMock] = useState(false);

  const load = useCallback(async () => {
    try {
      setError(null);
      const [d, h] = await Promise.all([api.deals(), api.health()]);
      setDeals(d);
      setMock(h.mock);
      // BOCW progress for each worker with a site deal
      const workers = [...new Set(d.filter((x) => x.mode === 'site').map((x) => x.worker_id))];
      setBocw(await Promise.all(workers.map((id) => api.bocw(id))));
    } catch (e: any) {
      setError(`सर्वर से जुड़ नहीं पाए · Can't reach the server (${e.message})`);
    }
  }, []);
  useFocusEffect(useCallback(() => { void load(); }, [load]));
  usePolling(load, 5000);   // the other phone's changes appear here by themselves

  const shown = (deals ?? []).filter((d) => d.mode === mode);
  const totalDue = shown.reduce((a, d) => a + Math.max(0, d.balance?.due ?? 0), 0);

  return (
    <SafeAreaView style={s.screen} edges={['top']}>
      <Screen refreshControl={<RefreshControl refreshing={false} onRefresh={load} tintColor={C.brand} />}>
        {/* brand header */}
        <View style={[s.row, { justifyContent: 'space-between', alignItems: 'flex-start' }]}>
          <View style={{ flex: 1 }}>
            <T kind="h1" style={{ color: C.brandDeep }}>ज़ुबान</T>
            <T kind="muted">{me ? `नमस्ते, ${me.name} 🙏` : 'बोला हुआ सौदा, पक्का हिसाब · Spoken deal, sealed hisab'}</T>
          </View>
          <View style={[s.row, { gap: 8 }]}>
            {mock ? <Pill label="DEMO" icon="flask" color={C.boss} /> : null}
            {!error && deals ? <Pill label="● लाइव" color={C.ok} /> : null}
            <Pressable onPress={() => { tap(); router.push('/check'); }} accessibilityRole="button" accessibilityLabel="System check"
              style={{ width: 44, height: 44, borderRadius: 22, backgroundColor: C.card, alignItems: 'center', justifyContent: 'center' }}>
              <Ionicons name="settings-sharp" size={22} color={C.muted} />
            </Pressable>
          </View>
        </View>

        {/* Site / Ghar */}
        <View style={{ flexDirection: 'row', backgroundColor: C.card, borderRadius: 20, padding: 5, gap: 4 }}>
          {(['site', 'ghar'] as const).map((m) => (
            <Pressable key={m} onPress={() => { tap(); setMode(m); }} accessibilityRole="tab" accessibilityState={{ selected: mode === m }}
              style={{ flex: 1, flexDirection: 'row', gap: 8, paddingVertical: 12, borderRadius: 16, alignItems: 'center',
                justifyContent: 'center', backgroundColor: mode === m ? C.ink : 'transparent' }}>
              <Ionicons name={m === 'site' ? 'construct' : 'home'} size={22} color={mode === m ? '#fff' : C.muted} />
              <T kind="label" style={{ color: mode === m ? '#fff' : C.muted }}>{m === 'site' ? 'साइट · Site' : 'घर · Ghar'}</T>
            </Pressable>
          ))}
        </View>

        <ErrorBox error={error} />
        {error ? <BigButton icon="pulse" variant="ghost" label="सिस्टम जाँच · System check" onPress={() => router.push('/check')} /> : null}

        {/* total due */}
        {deals && shown.length > 0 ? (
          <Hero>
            <T kind="label" style={{ color: '#FFE8D6' }}>{mode === 'ghar' ? 'घर के काम का बाकी' : 'कुल बाकी'} · Total due</T>
            <T kind="display" style={{ color: '#fff' }}>{rupees(totalDue)}</T>
            <T kind="small" style={{ color: '#FFE8D6' }}>{shown.length} सौदे · deals</T>
          </Hero>
        ) : null}

        <BigButton icon="mic" label={mode === 'ghar' ? 'नया घर का सौदा · New household deal' : 'नया सौदा · New deal'}
          onPress={() => router.push({ pathname: '/new', params: { mode } })} />

        {/* BOCW progress */}
        {mode === 'site' && bocw.map((b) => (
          <Pressable key={b.worker.id} onPress={() => router.push(`/bocw/${b.worker.id}`)} accessibilityRole="button">
            <Card style={{ gap: 10 }}>
              <View style={s.row}>
                <Avatar party={b.worker} size={44} />
                <View style={{ flex: 1 }}>
                  <T kind="h2">{b.worker.name} · लेबर कार्ड</T>
                  <T kind="small">BOCW 90 दिन · 90 confirmed days in 12 months</T>
                </View>
                <T kind="h1" style={{ color: b.eligible ? C.ok : C.brand }}>{b.days}<T kind="muted">/{b.target}</T></T>
              </View>
              <ProgressBar value={b.days} max={b.target} color={b.eligible ? C.ok : C.brand} />
            </Card>
          </Pressable>
        ))}

        {deals === null && !error ? <Loading /> : null}
        {deals && shown.length === 0 ? (
          <Empty icon={mode === 'ghar' ? 'home' : 'construct'}
            text={mode === 'ghar' ? 'घर का कोई सौदा नहीं · No household deals yet' : 'कोई सौदा नहीं · No deals yet'} />
        ) : null}

        {shown.map((d) => <DealRow key={d.id} deal={d} meId={me?.id} />)}
      </Screen>
    </SafeAreaView>
  );
}

function DealRow({ deal, meId }: { deal: Deal; meId?: number }) {
  const b = deal.balance;
  const due = b?.due ?? null;
  const playBalance = async () => {
    // in MY language when logged in, otherwise the worker's
    try { await speak((await api.hisab(deal.id, meId ?? deal.worker_id)).speech); } catch {}
  };
  return (
    <Card style={{ borderLeftWidth: 6, borderLeftColor: deal.status === 'sealed' ? C.ok : C.warn }}>
      <Pressable onPress={() => router.push(`/deal/${deal.id}`)} accessibilityRole="button"
        accessibilityLabel={`Open deal ${deal.worker.name} ${deal.other.name}`} style={{ gap: 14 }}>
        <View style={s.row}>
          <View style={{ flexDirection: 'row' }}>
            <Avatar party={deal.worker} size={46} />
            <View style={{ marginLeft: -12, borderRadius: 26, borderWidth: 3, borderColor: C.card }}>
              <Avatar party={deal.other} size={40} />
            </View>
          </View>
          <View style={{ flex: 1 }}>
            <T kind="h2" numberOfLines={1}>{deal.worker.name}</T>
            <T kind="muted" numberOfLines={1}>{deal.other.name}</T>
          </View>
          {deal.status === 'sealed'
            ? <Pill label="पक्का" icon="lock-closed" color={C.ok} />
            : <Pill label="अधूरा" icon="create" color={C.warn} />}
        </View>
        <View style={[s.row, { flexWrap: 'wrap', gap: 8 }]}>
          <Pill label={`${rupees(deal.rate)} ${deal.rate_unit ? UNIT_LABEL[deal.rate_unit] : ''}`} icon="cash" color={C.brandDeep} />
          {deal.work_type ? <Pill label={workLabel(deal.work_type).split(' · ')[0]} icon="hammer" color={C.muted} /> : null}
          {deal.site ? <Pill label={deal.site.split(',')[0]} icon="location" color={C.muted} /> : null}
          {deal.status === 'sealed' ? <Pill label="दोनों फ़ोन पर · Both phones" icon="phone-portrait" color={C.boss} /> : null}
        </View>
        {deal.needs_my_ok ? (
          <View style={[s.row, { gap: 8, backgroundColor: C.badSoft, padding: 10, borderRadius: 14 }]}>
            <Ionicons name="alert-circle" size={22} color={C.bad} />
            <T kind="label" style={{ color: C.bad, flex: 1 }}>{deal.needs_my_ok} बात आपकी हाँ का इंतज़ार कर रही है · waiting for your OK</T>
            <Ionicons name="chevron-forward" size={20} color={C.bad} />
          </View>
        ) : null}
      </Pressable>
      <View style={[s.row, { justifyContent: 'space-between' }]}>
        <Pressable onPress={() => router.push(`/deal/${deal.id}`)} style={{ flex: 1 }}>
          <T kind="small">बाकी · Due</T>
          <T kind="h1" style={{ color: (due ?? 0) > 0 ? C.brand : C.ok, fontSize: 32, lineHeight: 40 }}>
            {due == null ? '—' : rupees(due)}
          </T>
        </Pressable>
        <SpeakButton onPress={playBalance} />
      </View>
    </Card>
  );
}
