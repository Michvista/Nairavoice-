// Per device preferences, kept in this browser only. Language and "speak
// amounts aloud" live on the server with the account instead.
import { read, write } from './storage';

export type Appearance = 'standard' | 'yellow' | 'white';
export type TextSize = 'normal' | 'large' | 'larger';
export type Listening = 'auto' | 'phone' | 'yarngpt';

function load<T extends string>(key: string, fallback: T, allowed: readonly T[]): T {
  const value = read(key) as T | null;
  return value && allowed.includes(value) ? value : fallback;
}

class Prefs {
  appearance = $state<Appearance>(load('nv_appearance', 'standard', ['standard', 'yellow', 'white']));
  textSize = $state<TextSize>(load('nv_text', 'normal', ['normal', 'large', 'larger']));
  speechRate = $state(Number(read('nv_rate') ?? '1') || 1);
  haptics = $state(read('nv_haptics') !== 'off');
  listening = $state<Listening>(load('nv_listening', 'auto', ['auto', 'phone', 'yarngpt']));

  apply() {
    const root = document.documentElement;
    root.dataset.appearance = this.appearance;
    root.dataset.text = this.textSize;
    write('nv_appearance', this.appearance);
    write('nv_text', this.textSize);
    write('nv_rate', String(this.speechRate));
    write('nv_haptics', this.haptics ? 'on' : 'off');
    write('nv_listening', this.listening);
  }
}

export const prefs = new Prefs();
