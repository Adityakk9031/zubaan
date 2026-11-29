import { createAudioPlayer, setAudioModeAsync, type AudioPlayer } from 'expo-audio';
import { mediaUrl } from './api';
import type { Speech } from './types';

let current: AudioPlayer | null = null;

export function stopSpeaking() {
  if (current) {
    current.pause();
    current.remove();
    current = null;
  }
}

/** Play one backend speech clip; resolves when it finishes (or fails, so flows never get stuck). */
export async function speak(speech: Speech | null | undefined): Promise<void> {
  if (!speech?.url) return;
  stopSpeaking();
  // after recording, iOS routes audio to the earpiece unless recording mode is turned off
  await setAudioModeAsync({ allowsRecording: false, playsInSilentMode: true }).catch(() => {});
  return new Promise((resolve) => {
    const player = createAudioPlayer({ uri: mediaUrl(speech.url) });
    current = player;
    let done = false;
    const finish = () => {
      if (done) return;
      done = true;
      sub.remove();
      clearTimeout(guard);
      if (current === player) {
        player.remove();
        current = null;
      }
      resolve();
    };
    const sub = player.addListener('playbackStatusUpdate', (s) => {
      if (s.didJustFinish) finish();
    });
    // hard stop: never block a flow on a clip that won't report finishing
    const guard = setTimeout(finish, Math.max(4000, speech.text.length * 150));
    player.play();
  });
}

/** Play several clips one after another. */
export async function speakAll(list: (Speech | null | undefined)[]) {
  for (const s of list) await speak(s);
}
