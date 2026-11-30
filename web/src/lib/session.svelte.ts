// One API client, voice and signed in user shared by every page.
import { goto } from '$app/navigation';
import { Api, type Health, type Payment, type User } from './api';
import { Assistant, type Mode } from './assistant';
import { buzz } from './voice';
import { Voice } from './voice';

class Session {
  readonly api = new Api();
  readonly voice = new Voice(this.api);
  user = $state<User | null>(null);
  health = $state<Health | null>(null);
  caption = $state('');
  ready = $state(false);
  /** False until the browser lets the page make sound (after the first tap). */
  soundOn = $state(false);
  mode = $state<Mode>({ kind: 'idle' });
  /** The last finished payment, shown on screen until dismissed. */
  receipt = $state<Payment | null>(null);
  /** Count mode for Naira Eye, set when the user asks to count money. */
  countMode = $state(false);
  private started = false;

  readonly assistant = new Assistant(
    this.api,
    {
      say: (text) => this.say(text),
      buzz: (kind) => (kind === 'success' ? buzz.success() : buzz.error()),
      done: (payment) => (this.receipt = payment),
      open: (panel) => {
        this.countMode = panel === 'count';
        goto(panel === 'scam' ? '/scam' : '/eye');
      }
    },
    () => (this.mode = this.assistant.mode)
  );

  get language(): string {
    return this.user?.language ?? 'en';
  }

  say = (text: string) => {
    this.caption = text;
    this.voice.speak(text, this.language);
  };

  async start() {
    if (this.started) return;
    this.started = true;
    this.voice.onUnlock = () => (this.soundOn = true);
    try {
      this.health = await this.api.health();
      this.voice.serverSpeech = this.health.speech_provider !== 'mock';
    } catch {
      /* speech falls back to the browser voice */
    }
    if (this.api.token) {
      try {
        await this.refreshUser();
      } catch {
        this.api.token = null;
      }
    }
    this.ready = true;
  }

  async refreshUser() {
    this.user = await this.api.me();
    // The account's choice about speaking amounts without earphones.
    this.assistant.aloudAllowed = this.user.speak_amounts_without_earphones;
  }

  async signOut() {
    await this.api.logout();
    this.user = null;
    this.caption = '';
  }
}

export const session = new Session();
