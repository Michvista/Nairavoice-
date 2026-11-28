// Speaking and listening in the browser.
import type { Api } from './api';
import { prefs } from './prefs.svelte';

const LOCALES: Record<string, string> = { en: 'en-NG', pcm: 'en-NG', yo: 'yo-NG', ha: 'ha-NG', ig: 'ig-NG' };

export class Voice {
  private audio: HTMLAudioElement | null = null;
  /** True when the server has a real speech provider (not the mock). */
  serverSpeech = false;

  constructor(private api: Api) {}

  stop() {
    this.audio?.pause();
    if ('speechSynthesis' in window) speechSynthesis.cancel();
  }

  /** Speak with the server's Nigerian voices when available, else the browser's own. */
  async speak(text: string, language: string) {
    this.stop();
    if (this.serverSpeech) {
      try {
        const blob = await this.api.synthesize(text, language);
        this.audio = new Audio(URL.createObjectURL(blob));
        this.audio.playbackRate = prefs.speechRate;
        await this.audio.play();
        return;
      } catch {
        /* fall back to the browser voice */
      }
    }
    if (!('speechSynthesis' in window)) return;
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = LOCALES[language] ?? 'en-NG';
    utterance.rate = 0.95 * prefs.speechRate;
    speechSynthesis.speak(utterance);
  }
}

/** Records one command while the talk button is held. Audio is never kept. */
export class Recorder {
  private recorder: MediaRecorder | null = null;
  private chunks: Blob[] = [];
  private stream: MediaStream | null = null;

  static supported(): boolean {
    return typeof MediaRecorder !== 'undefined' && !!navigator.mediaDevices?.getUserMedia;
  }

  async start() {
    this.stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, sampleRate: 16000 } });
    const type = ['audio/webm;codecs=opus', 'audio/ogg;codecs=opus', 'audio/mp4'].find((t) => MediaRecorder.isTypeSupported(t));
    this.recorder = new MediaRecorder(this.stream, type ? { mimeType: type, audioBitsPerSecond: 16000 } : undefined);
    this.chunks = [];
    this.recorder.ondataavailable = (event) => this.chunks.push(event.data);
    this.recorder.start();
  }

  stop(): Promise<Blob | null> {
    const recorder = this.recorder;
    if (!recorder) return Promise.resolve(null);
    return new Promise((resolve) => {
      recorder.onstop = () => {
        this.stream?.getTracks().forEach((track) => track.stop());
        const blob = new Blob(this.chunks, { type: recorder.mimeType });
        this.recorder = null;
        this.chunks = [];
        resolve(blob.size ? blob : null);
      };
      recorder.stop();
    });
  }
}

/** Haptics where the browser supports them (Android Chrome). Same meanings as the app. */
function vibrate(pattern: number | number[]) {
  if (prefs.haptics) navigator.vibrate?.(pattern);
}

export const buzz = {
  listening: () => vibrate(60),
  success: () => vibrate([60, 120, 60]),
  error: () => vibrate(700),
  tick: () => vibrate(20),
  pattern: (pattern: number[]) => vibrate(pattern)
};
