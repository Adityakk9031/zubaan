import Ionicons from '@expo/vector-icons/Ionicons';
import { useFocusEffect, useLocalSearchParams } from 'expo-router';
import { useCallback, useState } from 'react';
import { Linking, View } from 'react-native';
import {
  Avatar, BigButton, C, Caption, Card, ErrorBox, Hero, IconTile, Loading, Pill, ProgressBar, Screen, SectionTitle,
  SpeakButton, s, T,
} from '../../components/ui';
import { api, mediaUrl } from '../../lib/api';
import { speak } from '../../lib/audio';
import { fullDate, workLabel } from '../../lib/format';
import type { BocwProgress } from '../../lib/types';

/** Flow 4: progress towards the 90 confirmed days a BOCW (labour card) registration needs. */
export default function Bocw() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const workerId = Number(id);
  const [p, setP] = useState<BocwProgress | null>(null);
  const [error, setError] = useState<string | null>(null);

  useFocusEffect(useCallback(() => {
    api.bocw(workerId).then((x) => { setP(x); void speak(x.speech); }).catch((e) => setError(e.message));
  }, [workerId]));

  if (!p) return <Screen><ErrorBox error={error} />{!error && <Loading />}</Screen>;
  const left = Math.max(0, p.target - p.days);

  return (
    <Screen>
      <Hero colors={p.eligible ? [C.ok, '#14532D'] : [C.brand, C.brandDeep]}>
        <View style={[s.row, { justifyContent: 'space-between' }]}>
          <View style={[s.row, { gap: 10 }]}>
            <Avatar party={p.worker} size={44} />
            <View>
              <T kind="h2" style={{ color: '#fff' }}>{p.worker.name}</T>
              <T kind="small" style={{ color: 'rgba(255,255,255,0.85)' }}>लेबर कार्ड · BOCW</T>
            </View>
          </View>
          <SpeakButton light onPress={() => speak(p.speech)} size={48} />
        </View>
        <View style={[s.row, { alignItems: 'flex-end', gap: 6 }]}>
          <T kind="display" style={{ color: '#fff', fontSize: 64, lineHeight: 74 }}>{p.days}</T>
          <T kind="h1" style={{ color: 'rgba(255,255,255,0.8)', marginBottom: 8 }}>/ {p.target} दिन</T>
        </View>
        <ProgressBar value={p.days} max={p.target} color="#fff" height={16} />
        <T kind="label" style={{ color: '#fff' }}>
          {p.eligible ? '🎉 90 दिन पूरे · Ready for the certificate' : `${left} दिन और · ${left} more confirmed days`}
        </T>
      </Hero>

      <Caption speech={p.speech} />

      <Card>
        <SectionTitle icon="information-circle" color={C.boss}>यह क्या है? · What is this?</SectionTitle>
        <T kind="muted">
          निर्माण मज़दूर को BOCW बोर्ड में पंजीकरण के लिए पिछले 12 महीनों में 90 दिन काम का प्रमाण चाहिए। सिर्फ़ ठेकेदार
          से पक्के किए गए दिन गिने जाते हैं।
        </T>
        <T kind="small">
          Construction workers need proof of 90 days of work in the last 12 months to register with the BOCW welfare board.
          Only days confirmed by the contractor count.
        </T>
      </Card>

      {p.eligible ? (
        <BigButton icon="document-text" variant="ok" label="प्रमाण पत्र PDF · Certificate PDF"
          onPress={() => Linking.openURL(mediaUrl(p.links.certificate))} />
      ) : (
        <BigButton icon="eye" variant="ghost" label="ड्राफ़्ट देखें · Preview draft PDF"
          onPress={() => Linking.openURL(mediaUrl(p.links.preview))} />
      )}

      <Card style={{ gap: 4 }}>
        <SectionTitle icon="briefcase">किन सौदों से · From which deals</SectionTitle>
        {p.deals.length === 0 ? <T kind="muted">अभी कोई पक्का दिन नहीं · No confirmed days yet</T> : null}
        {p.deals.map((d, i) => (
          <View key={d.deal_id} style={[s.row, { paddingVertical: 10, borderTopWidth: i ? 1 : 0, borderColor: C.line }]}>
            <IconTile icon="construct" color={C.worker} />
            <View style={{ flex: 1 }}>
              <T kind="label">{d.other} · {d.site ?? '—'}</T>
              <T kind="small">{workLabel(d.work_type)} · {fullDate(d.first)} → {fullDate(d.last)}</T>
            </View>
            <Pill label={`${d.days} दिन`} color={C.ok} />
          </View>
        ))}
      </Card>

      <View style={[s.row, { justifyContent: 'center', gap: 6 }]}>
        <Ionicons name="shield-checkmark" size={16} color={C.muted} />
        <T kind="small">आधार के सिर्फ़ आख़िरी 4 अंक छपते हैं · Only the last 4 Aadhaar digits are printed</T>
      </View>
    </Screen>
  );
}
