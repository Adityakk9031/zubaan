import Ionicons from '@expo/vector-icons/Ionicons';
import { useFocusEffect, useLocalSearchParams } from 'expo-router';
import { useCallback, useState } from 'react';
import { Pressable, View } from 'react-native';
import {
  Avatar, BigButton, C, Caption, Card, ErrorBox, Hero, IconTile, Loading, MicButton, NumberPad, Pill, Screen, SectionTitle,
  SpeakButton, s, T, tap, type IconName,
} from '../../../components/ui';
import { api } from '../../../lib/api';
import { speak } from '../../../lib/audio';
import { useAuth } from '../../../lib/auth';
import { usePolling } from '../../../lib/usePolling';
import { dueText, rupees, shortDate } from '../../../lib/format';
import type { Balance, Deal, LedgerEntry, Party, Speech } from '../../../lib/types';

const TYPE: Record<LedgerEntry['type'], { icon: IconName; label: string; color: string }> = {
  work_day: { icon: 'hammer', label: 'काम · Work', color: C.ok },
  payment: { icon: 'cash', label: 'पैसा · Paid', color: C.worker },
  advance: { icon: 'wallet', label: 'पेशगी · Advance', color: C.boss },
  leave: { icon: 'bed', label: 'छुट्टी · Leave', color: C.muted },
};

export default function Hisab() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const dealId = Number(id);
  const [deal, setDeal] = useState<Deal | null>(null);
  const [me, setMe] = useState<Party | null>(null);
  const [balance, setBalance] = useState<Balance | null>(null);
  const [entries, setEntries] = useState<LedgerEntry[]>([]);
  const [caption, setCaption] = useState<{ heard?: string; speech?: Speech } | null>(null);
  const [pad, setPad] = useState<null | 'payment' | 'advance'>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const { party: loggedIn } = useAuth();

  const refresh = useCallback(async (party: Party) => {
    const h = await api.hisab(dealId, party.id);
    setBalance(h.balance);
    setEntries(h.entries);
    return h;
  }, [dealId]);

  useFocusEffect(useCallback(() => {
    api.deal(dealId).then(async (d) => {
      setDeal(d);
      // logged in: open as yourself; otherwise as the worker
      const who = me ?? (loggedIn && [d.worker_id, d.other_id].includes(loggedIn.id) ? (loggedIn.id === d.worker_id ? d.worker : d.other) : d.worker);
      setMe(who);
      await refresh(who);
    }).catch((e) => setError(e.message));
  }, [dealId])); // eslint-disable-line react-hooks/exhaustive-deps -- keep the chosen person across refocus

  const run = async (fn: () => Promise<{ speech: Speech; transcript?: string }>) => {
    setBusy(true);
    setError(null);
    try {
      const r = await fn();
      setCaption({ heard: r.transcript, speech: r.speech });
      await refresh(me!);
      tap('success');
      await speak(r.speech);
    } catch (e: any) { setError(e.message); } finally { setBusy(false); }
  };

  // pick up what the other phone logs / confirms
  usePolling(() => { if (me && !busy) void refresh(me).catch(() => {}); }, 5000);

  const switchTo = async (p: Party) => { tap(); setMe(p); setCaption(null); await refresh(p).catch(() => {}); };

  if (!deal || !me) return <Screen><ErrorBox error={error} />{!error && <Loading />}</Screen>;
  const isWorker = me.id === deal.worker_id;
  const ghar = deal.mode === 'ghar';
  /** work days are confirmed by the other side; payments/advance/leave by the worker */
  const canConfirm = (e: LedgerEntry) => !e.confirmed_by_other && (e.type === 'work_day' ? !isWorker : isWorker);
  const waiting = entries.filter(canConfirm);
  const ordered = [...waiting, ...entries.filter((e) => !canConfirm(e))];   // what needs MY OK goes first
  const hearBalance = () => run(async () => ({ speech: (await refresh(me)).speech }));

  return (
    <Screen>
      {/* who is holding the phone */}
      <View style={{ flexDirection: 'row', backgroundColor: C.card, borderRadius: 22, padding: 6, gap: 6 }}>
        {[deal.worker, deal.other].map((p) => {
          const on = me.id === p.id;
          return (
            <Pressable key={p.id} onPress={() => switchTo(p)} accessibilityRole="tab" accessibilityState={{ selected: on }}
              style={[s.row, { flex: 1, padding: 8, borderRadius: 18, gap: 8, backgroundColor: on ? C.brandSoft : 'transparent' }]}>
              <Avatar party={p} size={40} />
              <View style={{ flex: 1 }}>
                <T kind="label" numberOfLines={1}>{p.name}</T>
                <T kind="small">{on ? 'फ़ोन इनके पास · has phone' : 'बदलें · switch'}</T>
              </View>
            </Pressable>
          );
        })}
      </View>

      {/* balance */}
      <Hero>
        <View style={[s.row, { justifyContent: 'space-between' }]}>
          <T kind="label" style={{ color: '#FFE8D6' }}>कितना बाकी? · Due</T>
          <SpeakButton light onPress={hearBalance} size={48} />
        </View>
        <T kind="display" style={{ color: '#fff' }}>{dueText(balance?.due)}</T>
        <View style={[s.row, { flexWrap: 'wrap', gap: 8 }]}>
          <Stat icon={ghar ? 'sunny' : 'hammer'} value={`${balance?.days_worked ?? 0}`} label={ghar ? 'दिन' : 'काम के दिन'} />
          {!ghar ? <Stat icon="checkmark-done" value={`${balance?.days_confirmed ?? 0}`} label="पक्के" /> : null}
          {ghar ? <Stat icon="bed" value={`${balance?.leave_days ?? 0}`} label="छुट्टी" /> : null}
          <Stat icon="cash" value={rupees(balance?.paid)} label="मिले" />
          <Stat icon="wallet" value={rupees(balance?.advance_remaining)} label="पेशगी बची" />
        </View>
        {ghar && balance?.extra_leave_days ? (
          <Pill label={`${balance.extra_leave_days} छुट्टी ज़्यादा → ${rupees(balance.leave_deduction)} कटे`} icon="alert-circle"
            color="#fff" soft="rgba(0,0,0,0.18)" />
        ) : null}
      </Hero>

      {waiting.length ? (
        <Card style={{ backgroundColor: C.badSoft, borderWidth: 2, borderColor: C.bad }}>
          <View style={s.row}>
            <Ionicons name="hand-left" size={28} color={C.bad} />
            <T kind="h2" style={{ color: C.bad, flex: 1 }}>
              {waiting.length} बात आपकी हाँ का इंतज़ार कर रही है · {waiting.length} waiting for your OK
            </T>
          </View>
          <T kind="small">नीचे हरे “पक्का · OK” बटन दबाइए · Tap the green OK buttons below</T>
        </Card>
      ) : null}

      {/* voice command */}
      <Card style={{ alignItems: 'stretch' }}>
        <MicButton disabled={busy}
          label={ghar ? "बोलिए: 'आज छुट्टी' · '6000 मिले'" : "बोलिए: 'आज काम किया' · '500 मिले'"}
          onDone={(uri) => run(() => api.hisabVoice(dealId, me.id, uri))} />
        {caption?.heard ? <T kind="muted" style={{ fontStyle: 'italic', textAlign: 'center' }}>“{caption.heard}”</T> : null}
        <Caption speech={caption?.speech} />
      </Card>
      <ErrorBox error={error} />

      {/* the same commands by tap */}
      <View style={{ gap: 10 }}>
        <View style={[s.row, { gap: 10 }]}>
          {ghar ? (
            <BigButton small icon="bed" label="आज छुट्टी · Leave" variant="boss" disabled={busy}
              onPress={() => run(() => api.hisabTap(dealId, me.id, 'leave', 1))} />
          ) : (
            <BigButton small icon="hammer" label="आज काम · Worked" variant="ok" disabled={busy}
              onPress={() => run(() => api.hisabTap(dealId, me.id, 'work_day'))} />
          )}
          <BigButton small icon="cash" label={isWorker ? 'पैसा मिला · Got' : 'पैसा दिया · Paid'} variant="worker" disabled={busy}
            onPress={() => setPad('payment')} />
        </View>
        <View style={[s.row, { gap: 10 }]}>
          {!ghar ? (
            <BigButton small icon="bed" label="छुट्टी · Leave" variant="ghost" disabled={busy}
              onPress={() => run(() => api.hisabTap(dealId, me.id, 'leave', 1))} />
          ) : null}
          <BigButton small icon="wallet" label="पेशगी · Advance" variant="boss" disabled={busy} onPress={() => setPad('advance')} />
        </View>
        {!isWorker ? (
          <BigButton small icon="help-circle" label="पेशगी कितनी बची? · Advance left?" variant="soft" disabled={busy}
            onPress={() => run(() => api.hisabTap(dealId, me.id, 'advance_remaining'))} />
        ) : null}
      </View>

      {/* entries */}
      <Card style={{ gap: 4 }}>
        <SectionTitle icon="list">हिसाब की लाइनें · Entries</SectionTitle>
        {entries.length === 0 ? <T kind="muted">अभी कुछ नहीं · Nothing yet</T> : null}
        {ordered.map((e, i) => {
          const t = TYPE[e.type];
          return (
            <View key={e.id} style={[s.row, { paddingVertical: 10, borderTopWidth: i ? 1 : 0, borderColor: C.line }]}>
              <IconTile icon={t.icon} color={t.color} size={42} />
              <View style={{ flex: 1 }}>
                <T kind="label">
                  {t.label}{e.amount != null ? `  ${e.type === 'leave' ? `${e.amount} दिन` : rupees(e.amount)}` : ''}
                </T>
                <T kind="small">{shortDate(e.date)}</T>
              </View>
              {e.confirmed_by_other ? (
                <Ionicons name="checkmark-done-circle" size={30} color={C.ok} accessibilityLabel="Confirmed" />
              ) : canConfirm(e) ? (
                <Pressable disabled={busy} onPress={() => run(() => api.confirm(e.id, me.id))} accessibilityRole="button"
                  style={({ pressed }) => [s.row, { gap: 6, backgroundColor: C.ok, paddingVertical: 10, paddingHorizontal: 14,
                    borderRadius: 999 }, pressed && { opacity: 0.8 }]}>
                  <Ionicons name="checkmark" size={20} color="#fff" />
                  <T kind="label" style={{ color: '#fff' }}>पक्का · OK</T>
                </Pressable>
              ) : (
                <Pill label="कच्चा" icon="time" color={C.warn} />
              )}
            </View>
          );
        })}
      </Card>

      <NumberPad
        key={pad ?? 'closed'}
        visible={pad !== null}
        icon={pad === 'advance' ? 'wallet' : 'cash'}
        title={pad === 'advance' ? 'पेशगी कितनी? · Advance amount' : isWorker ? 'कितने मिले? · Amount got' : 'कितने दिए? · Amount paid'}
        onCancel={() => setPad(null)}
        onDone={(n) => { const type = pad!; setPad(null); void run(() => api.hisabTap(dealId, me.id, type, n)); }}
      />
    </Screen>
  );
}

function Stat({ icon, value, label }: { icon: IconName; value: string; label: string }) {
  return (
    <View style={{ backgroundColor: 'rgba(255,255,255,0.16)', borderRadius: 16, paddingVertical: 8, paddingHorizontal: 12,
      minWidth: 74, alignItems: 'center' }}>
      <Ionicons name={icon} size={18} color="#FFE8D6" />
      <T kind="label" style={{ color: '#fff' }}>{value}</T>
      <T kind="small" style={{ color: '#FFE8D6' }}>{label}</T>
    </View>
  );
}
