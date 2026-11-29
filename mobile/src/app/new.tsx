import Ionicons from '@expo/vector-icons/Ionicons';
import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';
import { Pressable, TextInput, View } from 'react-native';
import { TermsList } from '../components/TermsList';
import {
  Avatar, BigButton, C, Caption, Card, ErrorBox, F, Hero, IconTile, Loading, MicButton, Pill, Screen, s, SectionTitle, T, tap,
} from '../components/ui';
import { api } from '../lib/api';
import { speak, speakAll, stopSpeaking } from '../lib/audio';
import { useAuth } from '../lib/auth';
import { FIELD, fieldValue, LANG_LABEL, ROLE_LABEL } from '../lib/format';
import type { Deal, Lang, Party, Prompt, Role, Speech } from '../lib/types';

type Who = 'worker' | 'other';
type Step =
  | { k: 'parties' }
  | { k: 'notice'; who: Who }
  | { k: 'deal'; who: Who }
  | { k: 'pass' }
  | { k: 'working'; label: string }
  | { k: 'prompts' }
  | { k: 'sealed'; code: string };

export default function NewDeal() {
  const { mode = 'site' } = useLocalSearchParams<{ mode?: 'site' | 'ghar' }>();
  const [step, setStep] = useState<Step>({ k: 'parties' });
  const [deal, setDeal] = useState<Deal | null>(null);
  const [prompts, setPrompts] = useState<Prompt[]>([]);
  const [caption, setCaption] = useState<Speech[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [sealTried, setSealTried] = useState(false);

  useEffect(() => () => stopSpeaking(), []);

  /** Show and say one or more clips. */
  const say = async (...list: (Speech | null | undefined)[]) => {
    const clean = list.filter(Boolean) as Speech[];
    setCaption(clean);
    await speakAll(clean);
  };

  const guard = async (fn: () => Promise<void>) => {
    setBusy(true);
    setError(null);
    try { await fn(); } catch (e: any) { setError(e.message); } finally { setBusy(false); }
  };

  const party = (who: Who) => (who === 'worker' ? deal!.worker : deal!.other);

  // ── steps ──────────────────────────────────────────────────────────
  const start = (worker: Party, other: Party) => guard(async () => {
    const d = await api.createDeal(worker.id, other.id, mode);
    setDeal(d);
    await goNotice(d, 'worker');
  });

  const goNotice = async (d: Deal, who: Who) => {
    setStep({ k: 'notice', who });
    const p = who === 'worker' ? d.worker : d.other;
    await say(await api.notice(d.id, p.id));
  };

  const onNotice = (who: Who) => (uri: string) => guard(async () => {
    const r = await api.upload(deal!.id, uri, { party_id: party(who).id, kind: 'consent', purpose: 'notice' });
    if (r.ok) setStep({ k: 'deal', who });
    await say(r.speech);
  });

  const onDeal = (who: Who) => (uri: string) => guard(async () => {
    setStep({ k: 'working', label: 'सुन रहे हैं · Listening…' });
    const r = await api.upload(deal!.id, uri, { party_id: party(who).id, kind: 'deal' })
      .catch((e) => { setStep({ k: 'deal', who }); throw e; });
    if (who === 'worker') {
      setStep({ k: 'pass' });
      await say(r.speech);
    } else {
      setStep({ k: 'working', label: 'सौदा समझ रहे हैं · Understanding the deal…' });
      const x = await api.extract(deal!.id).catch((e) => { setStep({ k: 'deal', who }); throw e; });
      setDeal(x.deal);
      setPrompts(x.prompts);
      setStep({ k: 'prompts' });
    }
  });

  const applyResult = (r: { deal?: Deal; prompts?: Prompt[] }) => {
    if (r.deal) setDeal(r.deal);
    if (r.prompts) setPrompts(r.prompts);
  };

  const doSeal = () => guard(async () => {
    setSealTried(true);
    setStep({ k: 'working', label: 'सील कर रहे हैं · Sealing…' });
    const r = await api.seal(deal!.id).catch((e) => { setStep({ k: 'prompts' }); throw e; });
    setDeal(r.deal);
    tap('success');
    setStep({ k: 'sealed', code: r.seal_code });
    await say(r.speech[String(r.deal.worker_id)], r.speech[String(r.deal.other_id)]);
  });

  // ── render ─────────────────────────────────────────────────────────
  return (
    <Screen>
      {deal && step.k !== 'parties' ? <Progress step={step} /> : null}
      <ErrorBox error={error} />

      {step.k === 'parties' && <PickParties mode={mode} onStart={start} busy={busy} />}

      {step.k === 'notice' && deal && (
        <Speaker party={party(step.who)} icon="shield-checkmark" title="रिकॉर्ड की इजाज़त · Consent">
          <Caption speech={caption[0]} />
          <MicButton onDone={onNotice(step.who)} disabled={busy} label="'हाँ' बोलिए · Say 'haan'" />
        </Speaker>
      )}

      {step.k === 'deal' && deal && (
        <Speaker party={party(step.who)} icon="mic" title="अपना सौदा बोलिए · Say the deal">
          <Caption speech={caption[0]} />
          <View style={[s.row, { justifyContent: 'center', flexWrap: 'wrap', gap: 10 }]}>
            {(mode === 'ghar'
              ? (['cash', 'today', 'bed', 'wallet'] as const)
              : (['cash', 'calendar', 'today', 'wallet', 'location'] as const)
            ).map((i) => <IconTile key={i} icon={i} color={C.muted} size={46} />)}
          </View>
          <MicButton onDone={onDeal(step.who)} disabled={busy} label="बोलिए, फिर दबाएँ · Speak, then tap" />
        </Speaker>
      )}

      {step.k === 'pass' && deal && (
        <Hero colors={[C.boss, '#312E81']} style={{ alignItems: 'center', gap: 16, paddingVertical: 30 }}>
          <View style={[s.row, { gap: 14 }]}>
            <Avatar party={deal.worker} size={60} />
            <Ionicons name="phone-portrait" size={46} color="#fff" />
            <Ionicons name="arrow-forward" size={30} color="#C7D2FE" />
            <Avatar party={deal.other} size={60} />
          </View>
          <T kind="h1" style={{ color: '#fff', textAlign: 'center' }}>फ़ोन {deal.other.name} को दीजिए</T>
          <T style={{ color: '#E0E7FF' }}>Pass the phone to {deal.other.name}</T>
          <Caption speech={caption[0]} style={{ alignSelf: 'stretch' }} />
          <View style={{ alignSelf: 'stretch' }}>
            <BigButton icon="hand-right" label="फ़ोन मिल गया · I have the phone" color="#fff" variant="soft"
              onPress={() => guard(() => goNotice(deal, 'other'))} />
          </View>
        </Hero>
      )}

      {step.k === 'working' && <Loading label={step.label} />}

      {step.k === 'prompts' && deal && (
        <Prompts deal={deal} prompts={prompts} busy={busy} guard={guard} say={say} caption={caption}
          applyResult={applyResult} onReady={doSeal} autoSeal={!sealTried} />
      )}

      {step.k === 'sealed' && deal && (
        <>
          <Hero colors={[C.ok, '#14532D']} style={{ alignItems: 'center', paddingVertical: 30 }}>
            <View style={{ width: 84, height: 84, borderRadius: 42, backgroundColor: 'rgba(255,255,255,0.18)',
              alignItems: 'center', justifyContent: 'center' }}>
              <Ionicons name="lock-closed" size={46} color="#fff" />
            </View>
            <T kind="h1" style={{ color: '#fff' }}>सौदा पक्का · Sealed</T>
            <T kind="display" style={{ color: '#fff', letterSpacing: 4 }}>{step.code}</T>
            <Pill label={`SMS → ${deal.worker.name}, ${deal.other.name} (mock)`} icon="chatbubble-ellipses" color="#fff" soft="rgba(255,255,255,0.18)" />
          </Hero>
          {caption.map((c, i) => <Caption key={i} speech={c} />)}
          <BigButton icon="document-text" label="सौदा देखें · Open deal" onPress={() => router.replace(`/deal/${deal.id}`)} />
        </>
      )}
    </Screen>
  );
}

// ── pieces ───────────────────────────────────────────────────────────

function Progress({ step }: { step: Step }) {
  const order = ['notice', 'deal', 'prompts', 'sealed'];
  const at = step.k === 'pass' ? 1 : step.k === 'working' ? 2 : Math.max(0, order.indexOf(step.k));
  const items = [
    { icon: 'shield-checkmark', label: 'इजाज़त' }, { icon: 'mic', label: 'सौदा' },
    { icon: 'chatbubbles', label: 'मिलान' }, { icon: 'lock-closed', label: 'सील' },
  ] as const;
  return (
    <View style={[s.row, { justifyContent: 'space-between', paddingHorizontal: 4 }]}>
      {items.map((it, i) => (
        <View key={it.icon} style={[s.row, { gap: 0, flex: i < items.length - 1 ? 1 : 0 }]}>
          <View style={{ alignItems: 'center', gap: 4 }}>
            <View style={{ width: 44, height: 44, borderRadius: 22, alignItems: 'center', justifyContent: 'center',
              backgroundColor: i < at ? C.ok : i === at ? C.brand : C.line }}>
              <Ionicons name={i < at ? 'checkmark' : it.icon} size={22} color="#fff" />
            </View>
            <T kind="small" style={{ color: i <= at ? C.ink : C.muted }}>{it.label}</T>
          </View>
          {i < items.length - 1 ? <View style={{ flex: 1, height: 3, marginBottom: 20, marginHorizontal: 4, borderRadius: 2,
            backgroundColor: i < at ? C.ok : C.line }} /> : null}
        </View>
      ))}
    </View>
  );
}

function Speaker({ party, title, icon, children }: { party: Party; title: string; icon: any; children: React.ReactNode }) {
  const isWorker = party.role === 'worker';
  return (
    <Card style={{ gap: 18 }}>
      <View style={[s.row, { backgroundColor: isWorker ? C.workerSoft : C.bossSoft, padding: 12, borderRadius: 20 }]}>
        <Avatar party={party} size={56} />
        <View style={{ flex: 1 }}>
          <T kind="h1" style={{ fontSize: 24, lineHeight: 30 }}>{party.name}</T>
          <T kind="small">{ROLE_LABEL[party.role]} · {LANG_LABEL[party.language]}</T>
        </View>
        <Ionicons name="hand-left" size={26} color={isWorker ? C.worker : C.boss} accessibilityLabel="Their turn" />
      </View>
      <SectionTitle icon={icon}>{title}</SectionTitle>
      {children}
    </Card>
  );
}

function PickParties({ mode, onStart, busy }: { mode: string; onStart: (w: Party, o: Party) => void; busy: boolean }) {
  const { party: me } = useAuth();
  const [parties, setParties] = useState<Party[] | null>(null);
  // logged in: you are already one of the two people
  const [worker, setWorker] = useState<Party | null>(me?.role === 'worker' ? me : null);
  const [other, setOther] = useState<Party | null>(me && me.role !== 'worker' ? me : null);
  const [adding, setAdding] = useState(false);
  const load = () => api.parties().then(setParties).catch(() => setParties([]));
  useEffect(() => { void load(); }, []);

  if (!parties) return <Loading />;
  const otherRole: Role = mode === 'ghar' ? 'employer' : 'thekedar';
  const workers = parties.filter((p) => p.role === 'worker');
  const others = parties.filter((p) => p.role !== 'worker' && (mode === 'ghar' ? p.role === 'employer' : p.role !== 'employer'));
  const pick = (list: Party[], sel: Party | null, set: (p: Party) => void) => (
    <View style={{ gap: 10 }}>
      {list.length === 0 ? <T kind="muted">कोई नहीं · nobody yet — add below</T> : null}
      {list.map((p) => {
        const on = sel?.id === p.id;
        return (
          <Pressable key={p.id} onPress={() => { tap(); set(p); }} accessibilityRole="radio" accessibilityState={{ selected: on }}
            style={[s.row, { padding: 12, borderRadius: 18, borderWidth: 2, borderColor: on ? C.brand : C.line,
              backgroundColor: on ? C.brandSoft : C.card }]}>
            <Avatar party={p} />
            <View style={{ flex: 1 }}>
              <T kind="h2">{p.name}</T>
              <T kind="small">{LANG_LABEL[p.language]}</T>
            </View>
            <Ionicons name={on ? 'checkmark-circle' : 'ellipse-outline'} size={30} color={on ? C.brand : C.line} />
          </Pressable>
        );
      })}
    </View>
  );

  return (
    <View style={{ gap: 16 }}>
      {mode === 'ghar' ? <Pill label="घर का काम · Household mode" icon="home" color={C.boss} /> : null}
      <Card>
        <SectionTitle icon="construct" color={C.worker}>{mode === 'ghar' ? 'काम करने वाली / वाले · Worker' : 'मज़दूर · Worker'}</SectionTitle>
        {pick(workers, worker, setWorker)}
      </Card>
      <Card>
        <SectionTitle icon={mode === 'ghar' ? 'home' : 'briefcase'} color={C.boss}>
          {mode === 'ghar' ? 'मालिक · Employer' : 'ठेकेदार · Thekedar'}
        </SectionTitle>
        {pick(others, other, setOther)}
      </Card>
      {adding
        ? <AddParty otherRole={otherRole} onDone={(p) => { setAdding(false); void load(); if (p.role === 'worker') setWorker(p); else setOther(p); }} />
        : <BigButton icon="person-add" label="नया व्यक्ति · Add person" variant="ghost" onPress={() => setAdding(true)} />}
      <BigButton icon="mic" label="शुरू करें · Start" disabled={!worker || !other || busy} onPress={() => onStart(worker!, other!)} />
    </View>
  );
}

function AddParty({ otherRole, onDone }: { otherRole: Role; onDone: (p: Party) => void }) {
  const [name, setName] = useState('');
  const [phone, setPhone] = useState('');
  const [aadhaar, setAadhaar] = useState('');
  const [role, setRole] = useState<Role>('worker');
  const [language, setLanguage] = useState<Lang>('hi');
  const [err, setErr] = useState<string | null>(null);
  const chip = <V extends string>(value: V, cur: V, set: (v: V) => void, label: string) => (
    <Pressable key={value} onPress={() => { tap(); set(value); }}
      style={{ paddingHorizontal: 14, paddingVertical: 9, borderRadius: 999, borderWidth: 2,
        borderColor: cur === value ? C.brand : C.line, backgroundColor: cur === value ? C.brandSoft : C.card }}>
      <T kind="label">{label}</T>
    </Pressable>
  );
  const input = { fontFamily: F.body, fontSize: 19, borderRadius: 16, padding: 14, backgroundColor: C.bg, color: C.ink } as const;
  return (
    <Card>
      <SectionTitle icon="person-add">नया व्यक्ति · New person</SectionTitle>
      <TextInput placeholder="नाम · Name" placeholderTextColor={C.muted} value={name} onChangeText={setName} style={input} />
      <TextInput placeholder="फ़ोन · Phone" placeholderTextColor={C.muted} value={phone} onChangeText={setPhone} keyboardType="phone-pad" style={input} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
        {chip<Role>('worker', role, setRole, ROLE_LABEL.worker)}
        {chip<Role>(otherRole, role, setRole, ROLE_LABEL[otherRole])}
      </View>
      {role === 'worker' ? (
        <TextInput placeholder="आधार के आख़िरी 4 अंक · Aadhaar last 4 (optional)" placeholderTextColor={C.muted}
          value={aadhaar} onChangeText={(t) => setAadhaar(t.replace(/\D/g, '').slice(0, 4))} keyboardType="number-pad"
          maxLength={4} style={input} />
      ) : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
        {(['hi', 'od', 'bn', 'en'] as Lang[]).map((l) => chip<Lang>(l, language, setLanguage, LANG_LABEL[l]))}
      </View>
      {err ? <T kind="small" style={{ color: C.bad }}>{err}</T> : null}
      <BigButton icon="checkmark" variant="ok" label="जोड़ें · Add" disabled={!name.trim()}
        onPress={async () => {
          try {
            onDone(await api.createParty({ name: name.trim(), role, language, phone: phone || null,
              aadhaar_last4: role === 'worker' && aadhaar.length === 4 ? aadhaar : null }));
          } catch (e: any) { setErr(e.message); }
        }} />
    </Card>
  );
}

/** Missing fields, mismatches, min-wage warning, read-back + final "haan, manzoor". */
function Prompts({
  deal, prompts, busy, guard, say, caption, applyResult, onReady, autoSeal,
}: {
  deal: Deal; prompts: Prompt[]; busy: boolean; caption: Speech[];
  guard: (fn: () => Promise<void>) => Promise<void>;
  say: (...l: (Speech | null | undefined)[]) => Promise<void>;
  applyResult: (r: { deal?: Deal; prompts?: Prompt[] }) => void;
  onReady: () => void;
  autoSeal: boolean;
}) {
  const [wageHeard, setWageHeard] = useState(false);
  const [speakerPick, setSpeakerPick] = useState<{ key: string; id: number } | null>(null);

  const queue = prompts.filter((p) => !(wageHeard && p.type === 'min_wage'));
  const first = queue[0];
  const group = !first ? []
    : first.type === 'mismatch' ? queue.filter((p) => p.type === 'mismatch' && p.field === first.field)
    : first.type === 'min_wage' ? queue.filter((p) => p.type === 'min_wage')
    : [first];
  const key = group.map((p) => `${p.type}:${p.field}:${p.party_id}`).join('|');
  // who is answering: defaults to the person the prompt was for, until someone taps an avatar
  const speakerId = speakerPick?.key === key ? speakerPick.id : group[0]?.party_id ?? deal.worker_id;
  const setSpeakerId = (id: number) => setSpeakerPick({ key, id });

  // say each new prompt group once, when it appears
  useEffect(() => {
    if (group.length) void say(...group.map((p) => p.speech));
  }, [key]); // eslint-disable-line react-hooks/exhaustive-deps

  // nothing left to ask and both accepted -> seal (once; afterwards a button)
  useEffect(() => {
    if (!first && deal.complete && autoSeal) onReady();
  }, [first, deal.complete]); // eslint-disable-line react-hooks/exhaustive-deps

  const byId = (id: number) => (id === deal.worker_id ? deal.worker : deal.other);

  const answer = (field: string) => (uri: string) => guard(async () => {
    const r = await api.upload(deal.id, uri, { party_id: speakerId, kind: 'answer', field });
    applyResult(r);
    if (!r.understood) await say(r.speech);
  });

  const accept = (partyId: number) => (uri: string) => guard(async () => {
    const r = await api.upload(deal.id, uri, { party_id: partyId, kind: 'consent', purpose: 'accept' });
    await say(r.speech);
    // refetch: when both have accepted the queue empties and the effect above seals
    if (r.ok) {
      const [d, p] = await Promise.all([api.deal(deal.id), api.prompts(deal.id)]);
      applyResult({ deal: d, prompts: p });
    }
  });

  const settle = (field: string, value: string | number | null, skip = false) =>
    guard(async () => applyResult(await api.settle(deal.id, field, value, skip)));

  const accepted = Object.values(deal.accepted ?? {}).filter(Boolean).length;

  return (
    <View style={{ gap: 16 }}>
      <Card>
        <SectionTitle icon="document-text">सौदे की शर्तें · Terms</SectionTitle>
        <TermsList deal={deal} />
      </Card>

      {first?.type === 'ask' && first.field && (
        <Card>
          <SectionTitle icon={(FIELD[first.field]?.icon ?? 'help') as any} color={C.warn}>{FIELD[first.field]?.label} ?</SectionTitle>
          {caption.map((c, i) => <Caption key={i} speech={c} />)}
          <WhoSpeaks deal={deal} speakerId={speakerId} onPick={setSpeakerId} />
          <MicButton onDone={answer(first.field)} disabled={busy} label="जवाब बोलिए · Say the answer" />
          <BigButton small icon="close-circle" variant="ghost" label="यह सौदे में नहीं · Not in this deal"
            onPress={() => settle(first.field!, null, true)} disabled={busy} />
        </Card>
      )}

      {first?.type === 'mismatch' && first.field && (() => {
        const m = deal.pending?.mismatches.find((x) => x.field === first.field);
        return (
          <Card style={{ borderWidth: 2, borderColor: C.warnSoft }}>
            <SectionTitle icon="git-compare" color={C.warn}>{FIELD[first.field]?.label}: दो बातें · Two answers</SectionTitle>
            {caption.map((c, i) => <Caption key={i} speech={c} />)}
            {m ? (
              <View style={[s.row, { alignItems: 'stretch' }]}>
                {([[deal.worker, m.worker_said, 'worker'], [deal.other, m.other_said, 'boss']] as const).map(([p, v, variant]) => (
                  <View key={p.id} style={{ flex: 1, gap: 8, alignItems: 'center' }}>
                    <Avatar party={p} />
                    <T kind="small">{p.name}</T>
                    <View style={{ alignSelf: 'stretch' }}>
                      <BigButton icon="checkmark" label={fieldValue(first.field!, v)} variant={variant}
                        onPress={() => settle(first.field!, v)} disabled={busy} />
                    </View>
                  </View>
                ))}
              </View>
            ) : null}
            <T kind="muted" style={{ textAlign: 'center' }}>एक चुनिए, या मिलकर बोलिए · Pick one, or agree out loud</T>
            <WhoSpeaks deal={deal} speakerId={speakerId} onPick={setSpeakerId} />
            <MicButton onDone={answer(first.field)} disabled={busy} />
          </Card>
        );
      })()}

      {first?.type === 'min_wage' && (
        <Card style={{ backgroundColor: C.warnSoft }}>
          <SectionTitle icon="warning" color={C.warn}>न्यूनतम वेतन से कम · Below minimum wage</SectionTitle>
          {caption.map((c, i) => <Caption key={i} speech={c} />)}
          <BigButton icon="arrow-forward" label="समझ गए · Understood" onPress={() => setWageHeard(true)} />
        </Card>
      )}

      {first?.type === 'readback' && (
        <Speaker party={byId(first.party_id)} icon="ear" title="सुनिए और मंज़ूर कीजिए · Listen and agree">
          <Pill label={`${accepted}/2 मंज़ूर · agreed`} icon="people" color={C.ok} />
          {caption.map((c, i) => <Caption key={i} speech={c} />)}
          <BigButton small icon="refresh" variant="ghost" label="फिर से सुनें · Hear again" onPress={() => speak(first.speech)} />
          <MicButton onDone={accept(first.party_id)} disabled={busy} label="'हाँ, मंज़ूर' + अपना नाम · Say 'haan, manzoor' + name" />
        </Speaker>
      )}

      {!first && !deal.complete ? <Loading /> : null}
      {!first && deal.complete && !autoSeal ? (
        <BigButton icon="lock-closed" variant="ok" label="सील करें · Seal" onPress={onReady} disabled={busy} />
      ) : null}
    </View>
  );
}

function WhoSpeaks({ deal, speakerId, onPick }: { deal: Deal; speakerId: number; onPick: (id: number) => void }) {
  return (
    <View style={[s.row, { justifyContent: 'center', gap: 14 }]}>
      <T kind="small">कौन बोल रहा है?{'\n'}Who speaks?</T>
      {[deal.worker, deal.other].map((p) => (
        <Pressable key={p.id} onPress={() => { tap(); onPick(p.id); }} accessibilityLabel={p.name} style={{ alignItems: 'center', gap: 2 }}>
          <Avatar party={p} active={speakerId === p.id} />
          <T kind="small" style={{ color: speakerId === p.id ? C.ink : C.muted }}>{p.name}</T>
        </Pressable>
      ))}
    </View>
  );
}
