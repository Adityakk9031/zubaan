import Ionicons from '@expo/vector-icons/Ionicons';
import * as Haptics from 'expo-haptics';
import { LinearGradient } from 'expo-linear-gradient';
import { useEffect, useRef, useState } from 'react';
import {
  ActivityIndicator, Animated, Easing, Modal, Platform, Pressable, ScrollView, StyleSheet, Text, View,
  type ScrollViewProps, type TextStyle, type ViewStyle,
} from 'react-native';
import {
  RecordingPresets, requestRecordingPermissionsAsync, setAudioModeAsync, useAudioRecorder, useAudioRecorderState,
} from 'expo-audio';
import { speak } from '../lib/audio';
import type { Party, Speech } from '../lib/types';

// ── design tokens ───────────────────────────────────────────────────────
export const C = {
  bg: '#FBF5EC',
  card: '#FFFFFF',
  ink: '#221A12',
  muted: '#7A6E5F',
  line: '#EFE4D2',
  brand: '#D9480F',
  brandDeep: '#9A3412',
  brandSoft: '#FFE8D6',
  worker: '#0F766E',
  workerSoft: '#CCFBF1',
  boss: '#4338CA',
  bossSoft: '#E0E7FF',
  ok: '#15803D',
  okSoft: '#DCFCE7',
  warn: '#B45309',
  warnSoft: '#FEF3C7',
  bad: '#B91C1C',
  badSoft: '#FEE2E2',
};

/** Baloo 2 covers Latin + Devanagari; Odia/Bengali glyphs fall back to the system font. */
export const F = {
  display: 'Baloo2_800ExtraBold',
  bold: 'Baloo2_700Bold',
  semi: 'Baloo2_600SemiBold',
  body: 'Baloo2_500Medium',
};

export type IconName = React.ComponentProps<typeof Ionicons>['name'];

export const tap = (kind: 'light' | 'success' = 'light') => {
  if (Platform.OS === 'web') return;
  const p = kind === 'success'
    ? Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success)
    : Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light);
  p.catch(() => {});
};

const shadow: ViewStyle = Platform.select({
  web: { boxShadow: '0 6px 20px rgba(80, 45, 10, 0.08)' } as ViewStyle,
  default: { shadowColor: '#5A3210', shadowOpacity: 0.08, shadowRadius: 14, shadowOffset: { width: 0, height: 6 }, elevation: 3 },
})!;

// ── layout ──────────────────────────────────────────────────────────────

export function Screen({ children, ...rest }: ScrollViewProps & { children: React.ReactNode }) {
  return (
    <ScrollView style={s.screen} contentContainerStyle={s.scroll} keyboardShouldPersistTaps="handled" {...rest}>
      {children}
    </ScrollView>
  );
}

export function Card({ children, style }: { children: React.ReactNode; style?: ViewStyle | ViewStyle[] }) {
  return <View style={[s.card, shadow, style as ViewStyle]}>{children}</View>;
}

/** Saffron gradient card for the one number that matters on a screen. */
export function Hero({ children, style, colors }: { children: React.ReactNode; style?: ViewStyle; colors?: readonly [string, string] }) {
  return (
    <LinearGradient colors={colors ?? [C.brand, C.brandDeep]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }}
      style={[s.hero, shadow, style]}>
      {children}
    </LinearGradient>
  );
}

export function T({ children, style, kind = 'body', numberOfLines }: {
  children: React.ReactNode; style?: TextStyle | TextStyle[]; numberOfLines?: number;
  kind?: 'display' | 'h1' | 'h2' | 'body' | 'muted' | 'small' | 'label';
}) {
  return <Text style={[ts[kind], style as TextStyle]} numberOfLines={numberOfLines}>{children}</Text>;
}

export function SectionTitle({ icon, children, color = C.brand }: { icon: IconName; children: React.ReactNode; color?: string }) {
  return (
    <View style={[s.row, { gap: 10 }]}>
      <IconTile icon={icon} color={color} size={34} />
      <T kind="h2" style={{ flex: 1 }}>{children}</T>
    </View>
  );
}

export function IconTile({ icon, color = C.brand, soft, size = 44 }: { icon: IconName; color?: string; soft?: string; size?: number }) {
  return (
    <View style={{ width: size, height: size, borderRadius: size * 0.32, alignItems: 'center', justifyContent: 'center',
      backgroundColor: soft ?? color + '1A' }}>
      <Ionicons name={icon} size={size * 0.55} color={color} />
    </View>
  );
}

export function Pill({ label, icon, color = C.muted, soft }: { label: string; icon?: IconName; color?: string; soft?: string }) {
  return (
    <View style={[s.pill, { backgroundColor: soft ?? color + '1A' }]}>
      {icon ? <Ionicons name={icon} size={15} color={color} /> : null}
      <Text style={{ color, fontFamily: F.bold, fontSize: 14 }}>{label}</Text>
    </View>
  );
}

export function ProgressBar({ value, max, color = C.brand, height = 14 }: { value: number; max: number; color?: string; height?: number }) {
  const pct = Math.max(0, Math.min(1, max ? value / max : 0));
  return (
    <View style={{ height, borderRadius: height, backgroundColor: color + '22', overflow: 'hidden' }}>
      <View style={{ width: `${pct * 100}%`, height: '100%', borderRadius: height, backgroundColor: color }} />
    </View>
  );
}

export function Avatar({ party, size = 48, active }: { party: Party; size?: number; active?: boolean }) {
  const isWorker = party.role === 'worker';
  const bg = isWorker ? C.worker : C.boss;
  return (
    <View style={[{ width: size, height: size, borderRadius: size / 2, backgroundColor: bg, alignItems: 'center',
      justifyContent: 'center' }, active && { borderWidth: 4, borderColor: C.brand }]}>
      <Ionicons name={isWorker ? 'construct' : party.role === 'employer' ? 'home' : 'briefcase'} size={size * 0.46} color="#fff" />
    </View>
  );
}

// ── actions ─────────────────────────────────────────────────────────────

type Variant = 'primary' | 'ok' | 'worker' | 'boss' | 'soft' | 'ghost';

export function BigButton({ icon, label, onPress, variant = 'primary', color, disabled, small }: {
  icon: IconName; label: string; onPress: () => void; variant?: Variant; color?: string; disabled?: boolean; small?: boolean;
}) {
  const bg = color ?? { primary: C.brand, ok: C.ok, worker: C.worker, boss: C.boss, soft: C.brandSoft, ghost: 'transparent' }[variant];
  const fg = variant === 'soft' || variant === 'ghost' ? C.brandDeep : '#fff';
  const inner = (
    <>
      <Ionicons name={icon} size={small ? 24 : 30} color={fg} />
      <Text style={[s.bigText, { color: fg }, small && { fontSize: 16 }]} numberOfLines={2}>{label}</Text>
    </>
  );
  return (
    <Pressable accessibilityRole="button" accessibilityLabel={label} disabled={disabled}
      onPress={() => { tap(); onPress(); }}
      style={({ pressed }) => [small ? { flex: 1 } : null, disabled && { opacity: 0.4 }, pressed && { transform: [{ scale: 0.98 }] }]}>
      {variant === 'primary' && !color ? (
        <LinearGradient colors={[C.brand, C.brandDeep]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }}
          style={[s.big, small && s.bigSmall]}>{inner}</LinearGradient>
      ) : (
        <View style={[s.big, small && s.bigSmall, { backgroundColor: bg },
          variant === 'ghost' && { borderWidth: 2, borderColor: C.line }]}>{inner}</View>
      )}
    </Pressable>
  );
}

/** Round speaker button: every number on screen can also be heard. */
export function SpeakButton({ onPress, size = 56, light }: { onPress: () => void; size?: number; light?: boolean }) {
  return (
    <Pressable onPress={() => { tap(); onPress(); }} accessibilityLabel="Listen" accessibilityRole="button"
      style={({ pressed }) => [{ width: size, height: size, borderRadius: size / 2, alignItems: 'center', justifyContent: 'center',
        backgroundColor: light ? 'rgba(255,255,255,0.22)' : C.brandSoft }, pressed && { opacity: 0.7 }]}>
      <Ionicons name="volume-high" size={size * 0.5} color={light ? '#fff' : C.brand} />
    </Pressable>
  );
}

/** Sarvam's sync STT takes max 30 s; stop a little before. */
const MAX_SECONDS = 28;

/** Big round mic with a pulsing ring. Tap to start, tap again to stop (auto-stops at 28 s). */
export function MicButton({ onDone, disabled, label }: { onDone: (uri: string) => void; disabled?: boolean; label?: string }) {
  const recorder = useAudioRecorder(RecordingPresets.HIGH_QUALITY);
  const state = useAudioRecorderState(recorder, 250);
  const [busy, setBusy] = useState(false);
  const [micError, setMicError] = useState<string | null>(null);
  const stopping = useRef(false);
  const [pulse] = useState(() => new Animated.Value(0));

  useEffect(() => {
    if (!state.isRecording) { pulse.stopAnimation(); pulse.setValue(0); return; }
    const loop = Animated.loop(Animated.timing(pulse, { toValue: 1, duration: 1300, easing: Easing.out(Easing.quad), useNativeDriver: Platform.OS !== 'web' }));
    loop.start();
    return () => loop.stop();
  }, [state.isRecording, pulse]);

  const stop = async () => {
    if (stopping.current) return;
    stopping.current = true;
    await recorder.stop();
    await setAudioModeAsync({ allowsRecording: false, playsInSilentMode: true }).catch(() => {});
    stopping.current = false;
    tap('success');
    if (recorder.uri) onDone(recorder.uri);
  };

  useEffect(() => {
    if (state.isRecording && state.durationMillis >= MAX_SECONDS * 1000) void stop();
  }, [state.isRecording, state.durationMillis]); // eslint-disable-line react-hooks/exhaustive-deps

  const toggle = async () => {
    tap();
    if (state.isRecording) return stop();
    setBusy(true);
    setMicError(null);
    try {
      const perm = await requestRecordingPermissionsAsync();
      if (!perm.granted) { setMicError('माइक की इजाज़त दीजिए · Please allow the microphone'); return; }
      await setAudioModeAsync({ allowsRecording: true, playsInSilentMode: true });
      await recorder.prepareToRecordAsync();
      recorder.record();
    } catch {
      setMicError('माइक चालू नहीं हुआ · Microphone did not start');
    } finally {
      setBusy(false);
    }
  };

  const secs = Math.floor(state.durationMillis / 1000);
  const ring = {
    opacity: pulse.interpolate({ inputRange: [0, 1], outputRange: [0.55, 0] }),
    transform: [{ scale: pulse.interpolate({ inputRange: [0, 1], outputRange: [1, 1.45] }) }],
  };
  return (
    <View style={{ alignItems: 'center', gap: 14, paddingVertical: 8 }}>
      <View style={{ width: 176, height: 176, alignItems: 'center', justifyContent: 'center' }}>
        <Animated.View pointerEvents="none" style={[s.ring, ring]} />
        <Pressable accessibilityRole="button" accessibilityLabel={state.isRecording ? 'Stop recording' : 'Start recording'}
          disabled={disabled || busy} onPress={toggle}
          style={({ pressed }) => [(disabled || busy) && { opacity: 0.45 }, pressed && { transform: [{ scale: 0.95 }] }]}>
          <LinearGradient colors={state.isRecording ? ['#EF4444', '#991B1B'] : [C.brand, C.brandDeep]}
            start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={[s.mic, shadow]}>
            {busy ? <ActivityIndicator color="#fff" size="large" />
              : <Ionicons name={state.isRecording ? 'stop' : 'mic'} size={68} color="#fff" />}
          </LinearGradient>
        </Pressable>
      </View>
      {state.isRecording ? (
        <View style={{ alignItems: 'center', gap: 6, width: 220 }}>
          <ProgressBar value={state.durationMillis} max={MAX_SECONDS * 1000} color={C.bad} height={8} />
          <T kind="label" style={{ color: C.bad }}>● {secs}s · रोकने के लिए दबाएँ · tap to stop</T>
        </View>
      ) : (
        <T kind="label" style={{ textAlign: 'center' }}>{label ?? 'दबाकर बोलिए · Tap and speak'}</T>
      )}
      {micError ? <T kind="small" style={{ color: C.bad, textAlign: 'center' }}>{micError}</T> : null}
    </View>
  );
}

/** What the app just said, with a replay button. Everything spoken is also shown. */
export function Caption({ speech, style }: { speech: Speech | null | undefined; style?: ViewStyle }) {
  if (!speech) return null;
  return (
    <Pressable onPress={() => { tap(); void speak(speech); }} style={({ pressed }) => [s.caption, style, pressed && { opacity: 0.8 }]}
      accessibilityLabel="Play again">
      <View style={s.captionIcon}><Ionicons name="volume-high" size={20} color="#fff" /></View>
      <Text style={s.captionText}>{speech.text}</Text>
    </Pressable>
  );
}

export function Loading({ label }: { label?: string }) {
  return (
    <View style={{ padding: 40, alignItems: 'center', gap: 14 }}>
      <ActivityIndicator size="large" color={C.brand} />
      {label ? <T kind="muted">{label}</T> : null}
    </View>
  );
}

export function ErrorBox({ error }: { error: string | null }) {
  if (!error) return null;
  return (
    <View style={[s.row, { backgroundColor: C.badSoft, padding: 14, borderRadius: 16 }]}>
      <Ionicons name="alert-circle" size={24} color={C.bad} />
      <T style={{ color: C.bad, flex: 1 }}>{error}</T>
    </View>
  );
}

export function Empty({ icon, text }: { icon: IconName; text: string }) {
  return (
    <Card style={{ alignItems: 'center', paddingVertical: 28 }}>
      <IconTile icon={icon} color={C.muted} size={56} />
      <T kind="muted" style={{ textAlign: 'center' }}>{text}</T>
    </Card>
  );
}

/** Large digit pad for amounts. Give it a fresh `key` per use to reset. */
export function NumberPad({ visible, title, icon, onDone, onCancel }: {
  visible: boolean; title: string; icon: IconName; onDone: (n: number) => void; onCancel: () => void;
}) {
  const [v, setV] = useState('');
  const keys = ['1', '2', '3', '4', '5', '6', '7', '8', '9', '⌫', '0', '✓'];
  const press = (k: string) => {
    tap();
    if (k === '⌫') setV((x) => x.slice(0, -1));
    else if (k === '✓') { if (Number(v) > 0) onDone(Number(v)); }
    else if (v.length < 7) setV((x) => (x === '0' ? k : x + k));
  };
  return (
    <Modal visible={visible} transparent animationType="slide" onRequestClose={onCancel}>
      <View style={s.padWrap}>
        <View style={s.pad}>
          <View style={s.row}>
            <IconTile icon={icon} />
            <T kind="h2" style={{ flex: 1 }}>{title}</T>
            <Pressable onPress={onCancel} accessibilityLabel="Close"><Ionicons name="close-circle" size={36} color={C.muted} /></Pressable>
          </View>
          <Text style={s.padValue}>₹{v ? Number(v).toLocaleString('en-IN') : '0'}</Text>
          <View style={s.keys}>
            {keys.map((k) => (
              <Pressable key={k} onPress={() => press(k)} accessibilityLabel={k === '✓' ? 'Done' : k === '⌫' ? 'Delete' : k}
                style={({ pressed }) => [s.key, k === '✓' && { backgroundColor: C.ok }, pressed && { opacity: 0.7 }]}>
                <Text style={[s.keyText, k === '✓' && { color: '#fff' }]}>{k}</Text>
              </Pressable>
            ))}
          </View>
        </View>
      </View>
    </Modal>
  );
}

// ── styles ──────────────────────────────────────────────────────────────

export const ts = StyleSheet.create({
  display: { fontFamily: F.display, fontSize: 46, lineHeight: 56, color: C.ink },
  h1: { fontFamily: F.display, fontSize: 28, lineHeight: 36, color: C.ink },
  h2: { fontFamily: F.bold, fontSize: 20, lineHeight: 28, color: C.ink },
  body: { fontFamily: F.body, fontSize: 17, lineHeight: 25, color: C.ink },
  muted: { fontFamily: F.body, fontSize: 15, lineHeight: 22, color: C.muted },
  small: { fontFamily: F.body, fontSize: 13, lineHeight: 18, color: C.muted },
  label: { fontFamily: F.semi, fontSize: 16, lineHeight: 22, color: C.ink },
});

export const s = StyleSheet.create({
  screen: { flex: 1, backgroundColor: C.bg },
  scroll: { padding: 16, gap: 16, paddingBottom: 56, width: '100%', maxWidth: 560, alignSelf: 'center' },
  row: { flexDirection: 'row', alignItems: 'center', gap: 12 },
  card: { backgroundColor: C.card, borderRadius: 24, padding: 18, gap: 14 },
  hero: { borderRadius: 28, padding: 22, gap: 10 },
  pill: { flexDirection: 'row', alignItems: 'center', gap: 5, paddingHorizontal: 10, paddingVertical: 4, borderRadius: 999, alignSelf: 'flex-start' },
  mic: { width: 156, height: 156, borderRadius: 78, alignItems: 'center', justifyContent: 'center' },
  ring: { position: 'absolute', width: 156, height: 156, borderRadius: 78, backgroundColor: C.bad },
  caption: { flexDirection: 'row', gap: 12, alignItems: 'flex-start', backgroundColor: C.brandSoft, padding: 14, borderRadius: 20 },
  captionIcon: { width: 34, height: 34, borderRadius: 17, backgroundColor: C.brand, alignItems: 'center', justifyContent: 'center' },
  captionText: { fontFamily: F.body, fontSize: 18, lineHeight: 27, color: C.ink, flex: 1 },
  big: { minHeight: 68, borderRadius: 20, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 12, paddingHorizontal: 18 },
  bigSmall: { minHeight: 64, paddingHorizontal: 10, gap: 8 },
  bigText: { fontFamily: F.bold, fontSize: 19, lineHeight: 24, flexShrink: 1, textAlign: 'center' },
  padWrap: { flex: 1, justifyContent: 'flex-end', backgroundColor: 'rgba(34,26,18,0.45)' },
  pad: { backgroundColor: C.card, padding: 20, gap: 16, borderTopLeftRadius: 28, borderTopRightRadius: 28, width: '100%', maxWidth: 560, alignSelf: 'center' },
  padValue: { fontFamily: F.display, fontSize: 52, lineHeight: 64, textAlign: 'center', color: C.ink },
  keys: { flexDirection: 'row', flexWrap: 'wrap', gap: 10, justifyContent: 'center' },
  key: { width: '30%', height: 68, borderRadius: 18, backgroundColor: C.bg, alignItems: 'center', justifyContent: 'center' },
  keyText: { fontFamily: F.bold, fontSize: 30, lineHeight: 38, color: C.ink },
});
