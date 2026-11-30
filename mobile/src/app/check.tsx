import Ionicons from '@expo/vector-icons/Ionicons';
import { useFocusEffect } from 'expo-router';
import { useCallback, useState } from 'react';
import { TextInput, View } from 'react-native';
import { BigButton, C, Card, ErrorBox, F, Hero, IconTile, Loading, Pill, Screen, SectionTitle, s, T, tap, type IconName } from '../components/ui';
import { API_URL, api } from '../lib/api';
import { useAuth } from '../lib/auth';
import type { CheckResult, DeepCheck } from '../lib/types';

const META: Record<string, { icon: IconName; label: string }> = {
  config: { icon: 'options', label: 'सेटिंग · Settings (keys, URLs)' },
  database: { icon: 'server', label: 'Supabase डेटाबेस · Database' },
  sarvam_tts: { icon: 'volume-high', label: 'Sarvam आवाज़ · Text-to-speech' },
  sarvam_stt: { icon: 'mic', label: 'Sarvam सुनना · Speech-to-text' },
  sarvam_llm: { icon: 'sparkles', label: 'Sarvam LLM · sarvam-105b' },
  llm_fallback: { icon: 'git-branch', label: 'LLM fallback' },
};

/** Proves the three links work: app → server, server → Supabase, server → Sarvam. */
export default function SystemCheck() {
  const [server, setServer] = useState<{ ok: boolean; ms: number; mock?: boolean; auth?: string; startup?: string | null; keepalive?: string | null; error?: string } | null>(null);
  const [token, setToken] = useState('');
  const [deep, setDeep] = useState<DeepCheck | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const pingServer = useCallback(async () => {
    const t0 = Date.now();
    try {
      const h = await api.health();
      setServer({ ok: true, ms: Date.now() - t0, mock: h.mock, startup: h.startup_error, keepalive: h.keepalive, auth: h.auth });
    } catch (e: any) {
      setServer({ ok: false, ms: Date.now() - t0, error: e.message });
    }
  }, []);
  useFocusEffect(useCallback(() => { void pingServer(); }, [pingServer]));

  const runDeep = async () => {
    tap();
    setRunning(true);
    setError(null);
    setDeep(null);
    try {
      const r = await api.deepCheck(token.trim());
      setDeep(r);
      tap(r.ok ? 'success' : 'light');
    } catch (e: any) {
      setError(e.message);
    } finally {
      setRunning(false);
    }
  };

  const { enabled, signedIn, account, party, signOut } = useAuth();
  const allOk = server?.ok && deep?.ok;

  return (
    <Screen>
      {deep ? (
        <Hero colors={allOk ? [C.ok, '#14532D'] : [C.bad, '#7F1D1D']} style={{ alignItems: 'center' }}>
          <Ionicons name={allOk ? 'checkmark-circle' : 'alert-circle'} size={56} color="#fff" />
          <T kind="h1" style={{ color: '#fff', textAlign: 'center' }}>
            {allOk ? 'सब ठीक है · All connected' : 'कुछ ठीक नहीं · Something is broken'}
          </T>
          <T kind="small" style={{ color: 'rgba(255,255,255,0.85)' }}>{new Date(deep.at).toLocaleString()}</T>
        </Hero>
      ) : null}

      {/* 1. app -> server */}
      <Card>
        <SectionTitle icon="phone-portrait" color={C.boss}>1. ऐप → सर्वर · App → Server</SectionTitle>
        <T kind="small" style={{ fontFamily: F.semi }}>{API_URL}</T>
        {!server ? <Loading /> : (
          <Row ok={server.ok} title={server.ok ? `जुड़ गया · Reached in ${server.ms} ms` : 'नहीं जुड़ा · Not reachable'}
            error={server.error ?? server.startup ?? undefined}
            hint={!server.ok
              ? 'Check EXPO_PUBLIC_API_URL on zubaan-app (then redeploy it), and that zubaan-api is live in Render. A sleeping free server can take ~1 minute to wake: try again.'
              : server.startup ? 'The server started but its database setup failed. Run the full check below for the exact reason.' : undefined}>
            {server.ok ? (
              <View style={[s.row, { flexWrap: 'wrap', gap: 6 }]}>
                <Pill label={server.mock ? 'MOCK (no Sarvam calls)' : 'LIVE Sarvam'} icon={server.mock ? 'flask' : 'flash'}
                  color={server.mock ? C.warn : C.ok} />
                <Pill label={server.keepalive ? 'keep-alive ON' : 'keep-alive off'} icon="pulse" color={server.keepalive ? C.ok : C.muted} />
              </View>
            ) : null}
          </Row>
        )}
        <BigButton small icon="refresh" variant="ghost" label="फिर से · Retry" onPress={pingServer} />
      </Card>

      {/* login */}
      <Card>
        <SectionTitle icon="key" color={C.worker}>लॉगिन · Login</SectionTitle>
        {!enabled ? (
          <Row ok title="लॉगिन बंद · Login off (open app)"
            hint="To turn on login: set EXPO_PUBLIC_CLERK_PUBLISHABLE_KEY on zubaan-app, and AUTH_MODE=clerk + CLERK_PUBLISHABLE_KEY + CLERK_SECRET_KEY on zubaan-api." />
        ) : (
          <Row ok={signedIn && !!party}
            title={signedIn ? `${party?.name ?? 'नया · not registered'} · ${account?.phones?.[0] ?? account?.emails?.[0] ?? ''}` : 'लॉग इन नहीं · Not logged in'}
            hint={server?.ok && signedIn && server.auth === 'off'
              ? 'The app has login on but the server has AUTH_MODE=off: set AUTH_MODE=clerk on zubaan-api.' : undefined}>
            {signedIn ? <BigButton small icon="log-out" variant="ghost" label="लॉग आउट · Sign out" onPress={signOut} /> : null}
          </Row>
        )}
      </Card>

      {/* 2 + 3. server -> Supabase, server -> Sarvam */}
      <Card>
        <SectionTitle icon="pulse">2–3. सर्वर → Supabase + Sarvam</SectionTitle>
        <T kind="small">
          Real calls to Supabase and every Sarvam API (uses a few credits). Enter CHECK_TOKEN from Render → zubaan-api → Environment.
        </T>
        <TextInput value={token} onChangeText={setToken} placeholder="CHECK_TOKEN" placeholderTextColor={C.muted}
          autoCapitalize="none" autoCorrect={false} secureTextEntry
          style={{ fontFamily: F.body, fontSize: 18, borderRadius: 16, padding: 14, backgroundColor: C.bg, color: C.ink }} />
        <BigButton icon="play" label={running ? 'जाँच रहे हैं… · Checking…' : 'पूरी जाँच · Run full check'} onPress={runDeep}
          disabled={running || !server?.ok} />
        {running ? <Loading label="Supabase, TTS, STT, LLM… (10–40 s)" /> : null}
        <ErrorBox error={error} />
        {deep?.checks.map((c) => <CheckRow key={c.name} c={c} />)}
      </Card>
    </Screen>
  );
}

function CheckRow({ c }: { c: CheckResult }) {
  const meta = META[c.name] ?? { icon: 'ellipse' as IconName, label: c.name };
  const details: string[] = [];
  if (c.name === 'database' && c.rows) details.push(`rows: ${JSON.stringify(c.rows)}`, String(c.server ?? ''));
  if (c.name === 'sarvam_tts' && c.bytes) details.push(`${c.model} · ${c.speaker} · ${Math.round(Number(c.bytes) / 1024)} KB audio`);
  if (c.name === 'sarvam_stt' && c.transcript) details.push(`“${c.transcript}” · ${c.language}`);
  if ((c.name === 'sarvam_llm' || c.name === 'llm_fallback') && c.model) details.push(`${c.model}${c.tokens ? ` · ${c.tokens} tokens` : ''}`);
  if (c.skipped) details.push(String(c.skipped));
  if (c.name === 'config' && c.database_url && typeof c.database_url === 'object') {
    const d = c.database_url as { host?: string; port?: number; user?: string };
    details.push(`DB ${d.user}@${d.host}:${d.port}`);
  }
  return (
    <Row ok={c.ok} icon={meta.icon} title={meta.label} sub={`${c.ms} ms`} error={c.error} hint={c.hint ?? undefined}>
      {details.filter(Boolean).map((d) => <T key={d} kind="small" numberOfLines={3}>{d}</T>)}
    </Row>
  );
}

function Row({ ok, title, sub, error, hint, icon, children }: {
  ok: boolean; title: string; sub?: string; error?: string; hint?: string; icon?: IconName; children?: React.ReactNode;
}) {
  return (
    <View style={{ gap: 6, padding: 12, borderRadius: 18, backgroundColor: ok ? C.okSoft : C.badSoft }}>
      <View style={s.row}>
        {icon ? <IconTile icon={icon} color={ok ? C.ok : C.bad} size={36} /> : null}
        <View style={{ flex: 1 }}>
          <T kind="label">{title}</T>
          {sub ? <T kind="small">{sub}</T> : null}
        </View>
        <Ionicons name={ok ? 'checkmark-circle' : 'close-circle'} size={28} color={ok ? C.ok : C.bad} />
      </View>
      {children}
      {error ? <T kind="small" style={{ color: C.bad }} numberOfLines={4}>{error}</T> : null}
      {hint ? (
        <View style={[s.row, { alignItems: 'flex-start', gap: 6 }]}>
          <Ionicons name="bulb" size={16} color={C.warn} />
          <T kind="small" style={{ color: C.ink, flex: 1 }}>{hint}</T>
        </View>
      ) : null}
    </View>
  );
}
