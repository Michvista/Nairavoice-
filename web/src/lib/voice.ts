// Speaking and listening in the browser.
//
// Browsers only allow sound after the person has tapped or pressed a key on
// the page (Safari on iPhone is the strictest). Until then anything the app
// wants to say is kept, and spoken the moment sound is unlocked.
import type { Api } from './api';
import { prefs } from './prefs.svelte';

const LOCALES: Record<string, string> = { en: 'en-NG', pcm: 'en-NG', yo: 'yo-NG', ha: 'ha-NG', ig: 'ig-NG' };
// A tenth of a second of silence, used to unlock the audio element on iPhone.
const SILENCE =
  'data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAIA+AAACABAAZGF0YQAAAAA=';

function sentences(text: string): string[] {
  // Chrome stops long utterances after about fifteen seconds, so speak a
  // sentence at a time. Decimal points such as 2.5 are left alone.
  return text
    .split(/(?<=[.?!])\s+(?=[A-Z0-9"“])/)
    .map((s) => s.trim())
    .filter(Boolean);
}

export class Voice {
  /** True when the server has a real speech provider (not the mock). */
  serverSpeech = false;
  /** Called once when sound becomes available. */
  onUnlock: () => void = () => {};
  private unlocked = false;
  private pending: { text: string; language: string } | null = null;
  private element: HTMLAudioElement | null = null;
  private generation = 0;

  constructor(private api: Api) {}

  get soundOn(): boolean {
    return this.unlocked;
  }

  /** Must run inside a tap or key press. Safe to call many times. */
  unlock() {
    if (this.unlocked) return;
    this.unlocked = true;
    this.element = new Audio();
    this.element.src = SILENCE;
    this.element.play().catch(() => undefined);
    if ('speechSynthesis' in window) {
      const primer = new SpeechSynthesisUtterance(' ');
      primer.volume = 0;
      speechSynthesis.speak(primer);
      speechSynthesis.getVoices();
    }
    this.onUnlock();
    const pending = this.pending;
    this.pending = null;
    if (pending) this.speak(pending.text, pending.language);
  }

  stop() {
    this.generation += 1;
    this.element?.pause();
    if ('speechSynthesis' in window) speechSynthesis.cancel();
  }

  /** Speak with the server's Nigerian voices when available, else the browser's own. */
  async speak(text: string, language: string) {
    if (!text.trim()) return;
    if (!this.unlocked) {
      this.pending = { text, language };
      return;
    }
    this.stop();
    const mine = this.generation;
    if (this.serverSpeech && this.element) {
      try {
        const blob = await this.api.synthesize(text, language);
        if (mine !== this.generation) return;
        this.element.src = URL.createObjectURL(blob);
        this.element.playbackRate = prefs.speechRate;
        await this.element.play();
        return;
      } catch {
        if (mine !== this.generation) return;
        /* fall back to the browser voice */
      }
    }
    this.browserSpeak(text, language, mine);
  }

  private pickVoice(language: string): SpeechSynthesisVoice | undefined {
    const voices = speechSynthesis.getVoices();
    const locale = LOCALES[language] ?? 'en-NG';
    return (
      voices.find((v) => v.lang.replace('_', '-') === locale) ??
      voices.find((v) => v.lang.toLowerCase().startsWith(language === 'pcm' ? 'en' : language)) ??
      voices.find((v) => v.lang.replace('_', '-') === 'en-NG') ??
      voices.find((v) => /^en-(GB|ZA|US)/.test(v.lang.replace('_', '-'))) ??
      voices.find((v) => v.lang.startsWith('en'))
    );
  }

  private browserSpeak(text: string, language: string, mine: number) {
    if (!('speechSynthesis' in window)) return;
    const voice = this.pickVoice(language);
    // Speaking straight after cancel() is dropped by Chrome; wait a moment.
    setTimeout(() => {
      if (mine !== this.generation) return;
      speechSynthesis.resume();
      for (const part of sentences(text)) {
        const utterance = new SpeechSynthesisUtterance(part);
        if (voice) utterance.voice = voice;
        utterance.lang = voice?.lang ?? LOCALES[language] ?? 'en-NG';
        utterance.rate = 0.95 * prefs.speechRate;
        speechSynthesis.speak(utterance);
      }
    }, 80);
  }
}

/** Records one command for the server's speech provider. Audio is never kept. */
export class Recorder {
  private recorder: MediaRecorder | null = null;
  private chunks: Blob[] = [];
  private stream: MediaStream | null = null;

  static supported(): boolean {
    return typeof MediaRecorder !== 'undefined' && !!navigator.mediaDevices?.getUserMedia;
  }

  async start() {
    this.stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true } });
    const type = ['audio/webm;codecs=opus', 'audio/ogg;codecs=opus', 'audio/mp4'].find((t) => MediaRecorder.isTypeSupported(t));
    this.recorder = new MediaRecorder(this.stream, type ? { mimeType: type } : undefined);
    this.chunks = [];
    this.recorder.ondataavailable = (event) => {
      if (event.data.size) this.chunks.push(event.data);
    };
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

type RecognitionResultEvent = { resultIndex: number; results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal: boolean }> };
type Recognition = {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  maxAlternatives: number;
  start(): void;
  stop(): void;
  abort(): void;
  onresult: ((event: RecognitionResultEvent) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
};

/**
 * The browser's own speech recognition (Chrome, Edge, Safari). Used when the
 * server has no speech provider, so talking works in demo mode too. Audio
 * goes to the browser maker's service, not to NairaVoice.
 */
export class BrowserListener {
  private recognition: Recognition | null = null;
  private finalText = '';

  static supported(): boolean {
    return typeof window !== 'undefined' && ('SpeechRecognition' in window || 'webkitSpeechRecognition' in window);
  }

  start(
    language: string,
    handlers: { interim: (text: string) => void; done: (text: string) => void; failed: (reason: string) => void }
  ) {
    const Ctor = ((window as unknown as Record<string, unknown>).SpeechRecognition ??
      (window as unknown as Record<string, unknown>).webkitSpeechRecognition) as new () => Recognition;
    const recognition = new Ctor();
    recognition.lang = LOCALES[language] ?? 'en-NG';
    recognition.interimResults = true;
    recognition.continuous = false;
    recognition.maxAlternatives = 1;
    this.finalText = '';
    recognition.onresult = (event) => {
      let interim = '';
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const result = event.results[i];
        if (result.isFinal) this.finalText += result[0].transcript;
        else interim += result[0].transcript;
      }
      handlers.interim((this.finalText + ' ' + interim).trim());
    };
    recognition.onerror = (event) => handlers.failed(event.error);
    recognition.onend = () => {
      this.recognition = null;
      handlers.done(this.finalText.trim());
    };
    this.recognition = recognition;
    recognition.start();
  }

  stop() {
    this.recognition?.stop();
  }
}

function vibrate(pattern: number | number[]) {
  if (prefs.haptics) navigator.vibrate?.(pattern);
}

/** Haptics where the browser supports them (Android Chrome). Same meanings as the app. */
export const buzz = {
  listening: () => vibrate(60),
  success: () => vibrate([60, 120, 60]),
  error: () => vibrate(700),
  tick: () => vibrate(20),
  pattern: (pattern: number[]) => vibrate(pattern)
};
