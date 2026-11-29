import Ionicons from '@expo/vector-icons/Ionicons';
import { useFocusEffect, useLocalSearchParams } from 'expo-router';
import { useCallback, useState } from 'react';
import { Linking, Pressable, View } from 'react-native';
import {
  Avatar, BigButton, C, Card, ErrorBox, Hero, IconTile, Loading, Pill, Screen, SectionTitle, s, T, tap,
} from '../../../components/ui';
import { api, mediaUrl } from '../../../lib/api';
import { speak, stopSpeaking } from '../../../lib/audio';
import { fullDate, rupees, UNIT_LABEL, workLabel } from '../../../lib/format';
import type { ProofInfo, Recording } from '../../../lib/types';

const KIND: Record<string, { label: string; icon: any }> = {
  'consent:accept': { label: "'हाँ, मंज़ूर' · Final yes", icon: 'checkmark-done-circle' },
  'consent:notice': { label: 'रिकॉर्ड की इजाज़त · Recording consent', icon: 'shield-checkmark' },
  deal: { label: 'सौदा बोला · Said the deal', icon: 'mic' },
  answer: { label: 'जवाब · Answer', icon: 'chatbubble' },
};

/** Flow 5: everything needed to show the deal was agreed — clips, seal, downloadable pack. */
export default function Proof() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const dealId = Number(id);
  const [p, setP] = useState<ProofInfo | null>(null);
  const [playing, setPlaying] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  useFocusEffect(useCallback(() => {
    api.proof(dealId).then(setP).catch((e) => setError(e.message));
    return () => stopSpeaking();
  }, [dealId]));

  const play = async (r: Recording) => {
    tap();
    setPlaying(r.id);
    await speak({ url: r.url, text: r.transcript ?? '', language: r.language ?? 'hi' });
    setPlaying(null);
  };

  if (!p) return <Screen><ErrorBox error={error} />{!error && <Loading />}</Screen>;
  const d = p.deal;
  const others = p.recordings.filter((r) => r.kind === 'deal' || r.kind === 'answer');

  return (
    <Screen>
      {/* deal card */}
      <Hero colors={[C.ink, '#3F3428']}>
        <View style={[s.row, { justifyContent: 'space-between' }]}>
          <View style={[s.row, { gap: 8 }]}>
            <Avatar party={d.worker} size={40} />
            <Avatar party={d.other} size={40} />
          </View>
          <Pill label={p.verify.valid ? 'सील सही · Verified' : p.verify.sealed ? 'सील टूटी · Broken' : 'अधूरा · Draft'}
            icon={p.verify.valid ? 'shield-checkmark' : 'warning'} color="#fff"
            soft={p.verify.valid ? 'rgba(21,128,61,0.85)' : 'rgba(185,28,28,0.85)'} />
        </View>
        <T kind="h2" style={{ color: '#fff' }}>{d.worker.name} · {d.other.name}</T>
        <T kind="small" style={{ color: '#E9DFD0' }}>
          {rupees(d.rate)} {d.rate_unit ? UNIT_LABEL[d.rate_unit] : ''} · {workLabel(d.work_type)}{d.site ? ` · ${d.site}` : ''}
        </T>
        {d.seal_code ? (
          <View style={{ backgroundColor: 'rgba(255,255,255,0.1)', borderRadius: 18, padding: 12, alignItems: 'center' }}>
            <T kind="small" style={{ color: '#E9DFD0' }}>सील कोड · Seal code</T>
            <T kind="display" style={{ color: '#fff', letterSpacing: 4, fontSize: 40, lineHeight: 50 }}>{d.seal_code}</T>
          </View>
        ) : null}
      </Hero>

      <Card>
        <SectionTitle icon="mic-circle" color={C.ok}>सहमति की आवाज़ · Consent recordings</SectionTitle>
        <T kind="small">पहले {d.other.name} की आवाज़, फिर {d.worker.name} की · {d.other.name} first, then {d.worker.name}</T>
        {p.consent_clips.map((r) => <Clip key={r.id} r={r} playing={playing} onPlay={play} />)}
      </Card>

      {others.length ? (
        <Card>
          <SectionTitle icon="albums">सौदे की रिकॉर्डिंग · Deal recordings</SectionTitle>
          {others.map((r) => <Clip key={r.id} r={r} playing={playing} onPlay={play} />)}
        </Card>
      ) : null}

      <Card>
        <SectionTitle icon="archive" color={C.boss}>सबूत का पैकेट · Proof pack</SectionTitle>
        <View style={{ gap: 8 }}>
          {[
            ['musical-notes', 'सारी आवाज़ें · All audio clips'],
            ['document-text', 'लिखित बातें · Transcripts + terms'],
            ['finger-print', 'SHA-256 फ़िंगरप्रिंट · Fingerprints'],
            ['reader', 'हिंदी + English सारांश PDF · Summary PDF'],
            ['scale', 'BSA धारा 63 फ़ॉर्म (भाग A) · Sec 63 Part A template'],
          ].map(([icon, label]) => (
            <View key={label} style={[s.row, { gap: 10 }]}>
              <IconTile icon={icon as any} color={C.boss} size={32} />
              <T kind="body" style={{ flex: 1 }}>{label}</T>
            </View>
          ))}
        </View>
        <BigButton icon="download" variant="boss" label="सबूत डाउनलोड करें · Download proof pack"
          onPress={() => Linking.openURL(mediaUrl(p.links.zip))} />
        <BigButton small icon="reader" variant="ghost" label="सिर्फ़ सारांश PDF · Summary PDF only"
          onPress={() => Linking.openURL(mediaUrl(p.links.summary))} />
      </Card>

      <Pressable onPress={() => { tap(); void Linking.openURL(`tel:${p.labourline.tel}`); }} accessibilityRole="button"
        accessibilityLabel="Call India Labourline">
        <Hero colors={[C.worker, '#134E4A']} style={[s.row, { gap: 14 }] as any}>
          <View style={{ width: 56, height: 56, borderRadius: 28, backgroundColor: 'rgba(255,255,255,0.2)',
            alignItems: 'center', justifyContent: 'center' }}>
            <Ionicons name="call" size={28} color="#fff" />
          </View>
          <View style={{ flex: 1 }}>
            <T kind="h2" style={{ color: '#fff' }}>लेबरलाइन को फ़ोन करें</T>
            <T kind="label" style={{ color: '#CCFBF1' }}>India Labourline 1800-1800-999</T>
            <T kind="small" style={{ color: '#CCFBF1' }}>मुफ़्त मदद · Free help</T>
          </View>
        </Hero>
      </Pressable>

    </Screen>
  );
}

function Clip({ r, playing, onPlay }: { r: Recording; playing: number | null; onPlay: (r: Recording) => void }) {
  const k = KIND[r.kind === 'consent' ? `consent:${r.purpose}` : r.kind] ?? KIND.deal;
  const on = playing === r.id;
  return (
    <Pressable onPress={() => onPlay(r)} accessibilityRole="button" accessibilityLabel={`Play ${r.party?.name ?? ''} ${k.label}`}
      style={({ pressed }) => [s.row, { padding: 10, borderRadius: 18, backgroundColor: on ? C.brandSoft : C.bg },
        pressed && { opacity: 0.85 }]}>
      <View style={{ width: 50, height: 50, borderRadius: 25, backgroundColor: on ? C.brand : C.ink,
        alignItems: 'center', justifyContent: 'center' }}>
        <Ionicons name={on ? 'volume-high' : 'play'} size={24} color="#fff" />
      </View>
      <View style={{ flex: 1 }}>
        <T kind="label">{r.party?.name} · {k.label}</T>
        <T kind="small" numberOfLines={2}>“{r.transcript}”</T>
        <T kind="small">{fullDate(r.created_at)}</T>
      </View>
      <Ionicons name={k.icon} size={22} color={C.muted} />
    </Pressable>
  );
}
