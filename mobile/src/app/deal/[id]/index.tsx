import Ionicons from '@expo/vector-icons/Ionicons';
import { router, useFocusEffect, useLocalSearchParams } from 'expo-router';
import { useCallback, useState } from 'react';
import { Pressable, View } from 'react-native';
import { TermsList } from '../../../components/TermsList';
import {
  Avatar, BigButton, C, Caption, Card, ErrorBox, Hero, Loading, Pill, Screen, SectionTitle, SpeakButton, s, T,
} from '../../../components/ui';
import { api } from '../../../lib/api';
import { speak } from '../../../lib/audio';
import { usePolling } from '../../../lib/usePolling';
import { LANG_LABEL, ROLE_LABEL, dueText, fullDate } from '../../../lib/format';
import type { Deal, Speech } from '../../../lib/types';

export default function DealCard() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const dealId = Number(id);
  const [deal, setDeal] = useState<Deal | null>(null);
  const [valid, setValid] = useState<boolean | null>(null);
  const [caption, setCaption] = useState<Speech | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    api.deal(dealId).then(setDeal).catch((e) => setError(e.message));
    api.verify(dealId).then((v) => setValid(v.sealed ? v.valid : null)).catch(() => {});
  }, [dealId]);
  useFocusEffect(load);
  usePolling(load, 5000);

  const hear = async (partyId: number) => {
    try {
      const sp = await api.readback(dealId, partyId);
      setCaption(sp);
      await speak(sp);
    } catch (e: any) { setError(e.message); }
  };

  if (!deal) return <Screen><ErrorBox error={error} />{!error && <Loading />}</Screen>;
  const b = deal.balance;
  const sealed = deal.status === 'sealed';

  return (
    <Screen>
      <ErrorBox error={error} />

      {/* seal */}
      <Hero colors={sealed ? [C.ok, '#14532D'] : [C.warn, '#78350F']}>
        <View style={[s.row, { justifyContent: 'space-between' }]}>
          <Pill label={sealed ? 'पक्का सौदा · Sealed' : 'अधूरा · Draft'} icon={sealed ? 'lock-closed' : 'create'}
            color="#fff" soft="rgba(255,255,255,0.18)" />
          <Pill label={deal.mode === 'ghar' ? 'घर · Ghar' : 'साइट · Site'} icon={deal.mode === 'ghar' ? 'home' : 'construct'}
            color="#fff" soft="rgba(255,255,255,0.18)" />
        </View>
        {deal.seal_code ? <T kind="display" style={{ color: '#fff', letterSpacing: 4 }}>{deal.seal_code}</T> : null}
        <View style={[s.row, { justifyContent: 'space-between' }]}>
          <T kind="small" style={{ color: 'rgba(255,255,255,0.85)' }}>{fullDate(deal.created_at)}</T>
          {valid !== null ? (
            <Pill label={valid ? 'सील सही · Verified' : 'सील टूटी · Broken'} icon={valid ? 'shield-checkmark' : 'warning'}
              color="#fff" soft={valid ? 'rgba(255,255,255,0.18)' : C.bad} />
          ) : null}
        </View>
      </Hero>

      {/* parties: tap to hear the deal in that person's language */}
      <Card>
        <SectionTitle icon="people">दोनों पक्ष · Both sides</SectionTitle>
        {[deal.worker, deal.other].map((p) => (
          <View key={p.id} style={s.row}>
            <Avatar party={p} size={52} />
            <View style={{ flex: 1 }}>
              <T kind="h2">{p.name}</T>
              <T kind="small">{ROLE_LABEL[p.role]} · {LANG_LABEL[p.language]}</T>
            </View>
            <SpeakButton onPress={() => hear(p.id)} size={50} />
          </View>
        ))}
        <Caption speech={caption} />
      </Card>

      <Card>
        <SectionTitle icon="document-text">शर्तें · Terms</SectionTitle>
        <TermsList deal={deal} />
      </Card>

      {b ? (
        <Pressable onPress={() => router.push(`/deal/${deal.id}/hisab`)} accessibilityRole="button">
          <Card style={s.row}>
            <View style={{ flex: 1 }}>
              <T kind="small">बाकी · Due · {b.days_worked} दिन</T>
              <T kind="h1" style={{ color: (b.due ?? 0) > 0 ? C.brand : C.ok }}>{dueText(b.due)}</T>
            </View>
            <Ionicons name="chevron-forward" size={28} color={C.muted} />
          </Card>
        </Pressable>
      ) : null}

      <BigButton icon="book" label="हिसाब · Hisab" onPress={() => router.push(`/deal/${deal.id}/hisab`)} />
      <View style={[s.row, { gap: 10 }]}>
        <BigButton small icon="folder-open" variant="boss" label="सबूत · Proof" onPress={() => router.push(`/deal/${deal.id}/proof`)} />
        {deal.mode === 'site' ? (
          <BigButton small icon="ribbon" variant="worker" label="लेबर कार्ड · BOCW" onPress={() => router.push(`/bocw/${deal.worker_id}`)} />
        ) : null}
      </View>
    </Screen>
  );
}
