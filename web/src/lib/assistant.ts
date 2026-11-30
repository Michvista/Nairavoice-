// The conversation, ported from the Android app's Assistant.kt. Same rules:
// never guess an amount or a recipient, never move money without the PIN
// pad, ask before saying amounts out loud, and fall back to a numbered menu
// after two misunderstandings. No browser APIs here, so it is unit tested.
import { ApiError, OfflineError, type Beneficiary, type IntentResult, type Payment, type Speech } from './api';

export type Mode =
  | { kind: 'idle' }
  | { kind: 'choose_amount'; result: IntentResult }
  | { kind: 'choose_recipient'; amount: number; matches: Beneficiary[] }
  | { kind: 'confirm_intent'; result: IntentResult }
  | { kind: 'speak_aloud'; action: Amounts }
  | { kind: 'second_confirm'; payment: Payment }
  | { kind: 'approve_helper'; payment: Payment }
  | { kind: 'enter_pin'; payment: Payment; second: boolean }
  | { kind: 'menu' };

type Amounts = { kind: 'balance' } | { kind: 'transactions'; count: number };

export type Panel = 'none' | 'naira_eye' | 'count' | 'scam';

export interface AssistantApi {
  parse(text: string, language?: string): Promise<IntentResult>;
  balance(): Promise<{ speech: Speech }>;
  transactions(limit: number): Promise<{ items: { speech: Speech }[]; speech: Speech }>;
  createTransfer(account: string, bank: string, kobo: number): Promise<Payment>;
  createAirtime(kobo: number, network: string): Promise<Payment>;
  confirm(id: string, pin: string, second: boolean): Promise<Payment>;
  cancel(id: string): Promise<Payment>;
  pending(): Promise<Payment[]>;
}

export interface Output {
  say(text: string): void;
  buzz(kind: 'success' | 'error'): void;
  open(panel: Panel): void;
  /** A payment finished: show it on screen as well as saying it. */
  done?(payment: Payment): void;
}

/** Intents that are a fresh request, not an answer to the current question. */
const ANSWER_INTENTS = new Set(['unknown', 'cancel', 'repeat']);

export const PHRASES = {
  cancelled: 'Cancelled. No money moved.',
  enterPin: 'Enter your PIN on the pad.',
  yesOrNo: 'Please say yes or no.',
  chooseAgain: 'Sorry, which one? Please say it again.',
  aloudAsk: 'Should I say it out loud? Say yes, or put on earphones first.',
  aloudDeclined: 'Okay. Put on earphones and ask again.',
  menu: 'Say one for balance, two to send money, three for airtime.',
  sendHint: 'Say who and how much. For example: send two thousand to Bisi.',
  airtimeHint: 'Say how much airtime. For example: buy five hundred airtime.',
  alertsOnPhone: 'Bank alerts are read on the phone app, where your messages stay on your phone.',
  noNetwork: 'No network. Please try again in a moment.',
  generic: 'Something went wrong. Please try again.'
};

const YES = new Set(['yes', 'yeah', 'yep', 'ok', 'okay', 'sure', 'correct', 'approve', 'continue', 'beeni', 'bẹẹni', 'ee', 'eh', 'i']);
const NO = new Set(['no', 'nope', 'dont', "don't", 'cancel', 'rara', 'mba', "a'a", 'aa', 'leave']);

export function yesNo(text: string): boolean | null {
  const words = new Set(text.toLowerCase().split(/[^\p{L}']+/u).filter(Boolean));
  const yes = [...words].some((w) => YES.has(w));
  const no = [...words].some((w) => NO.has(w));
  if (yes && !no) return true;
  if (no && !yes) return false;
  return null;
}

export class Assistant {
  mode: Mode = { kind: 'idle' };
  lastSpoken = '';
  /** Set once the user agrees to hear amounts aloud in this browser session. */
  aloudAllowed = false;
  private misunderstood = 0;

  constructor(
    private api: AssistantApi,
    private out: Output,
    private onChange: () => void = () => {}
  ) {}

  private set(mode: Mode) {
    this.mode = mode;
    this.onChange();
  }

  private say(text: string | Speech) {
    this.lastSpoken = typeof text === 'string' ? text : text.text;
    this.out.say(this.lastSpoken);
    this.onChange();
  }

  /** Yes or No pressed on screen, for the same questions that accept a spoken answer. */
  async answerTap(yes: boolean) {
    await this.guarded(() => this.handle(yes ? 'yes' : 'no', {
      intent: 'unknown', confidence: 0, slots: { amount_kobo: null, amount_candidates_kobo: [], recipient: null, account_number: null, bank_code: null, network: null, phone: null, count: null },
      missing_slots: [], needs_pin: false, recipient_matches: [], speech: null
    }));
  }

  repeat() {
    if (this.lastSpoken) this.out.say(this.lastSpoken);
  }

  private async guarded(work: () => Promise<void>) {
    try {
      await work();
    } catch (error) {
      this.out.buzz('error');
      if (error instanceof ApiError) {
        if (error.code !== 'wrong_pin' && this.mode.kind === 'enter_pin') this.set({ kind: 'idle' });
        this.say(error.speech?.text ?? PHRASES.generic);
      } else if (error instanceof OfflineError) this.say(PHRASES.noNetwork);
      else throw error;
    }
  }

  /** A transcript from speech, or text typed instead. */
  heard(text: string, result: IntentResult) {
    return this.guarded(() => this.handle(text, result));
  }

  async typed(text: string, language?: string) {
    await this.guarded(async () => this.handle(text, await this.api.parse(text, language)));
  }

  pin(pin: string) {
    return this.guarded(async () => {
      if (this.mode.kind !== 'enter_pin') return;
      const { payment, second } = this.mode;
      const done = await this.api.confirm(payment.id, pin, second);
      this.set({ kind: 'idle' });
      this.out.buzz('success');
      this.out.done?.(done);
      this.say(done.speech);
    });
  }

  cancel() {
    return this.guarded(async () => {
      const payment = this.pendingPayment();
      if (payment) await this.api.cancel(payment.id).catch(() => undefined);
      this.set({ kind: 'idle' });
      this.say(PHRASES.cancelled);
    });
  }

  checkHelperRequests() {
    return this.guarded(async () => {
      if (this.mode.kind !== 'idle') return;
      const request = (await this.api.pending()).find((p) => p.requested_by_helper);
      if (!request) return;
      this.set({ kind: 'approve_helper', payment: request });
      this.say(request.speech);
    });
  }

  private pendingPayment(): Payment | null {
    const m = this.mode;
    if (m.kind === 'second_confirm' || m.kind === 'approve_helper' || m.kind === 'enter_pin') return m.payment;
    return null;
  }

  private async handle(text: string, result: IntentResult) {
    if (result.intent === 'cancel') return this.cancelNow();
    if (result.intent === 'repeat') return this.repeat();
    const m = this.mode;
    // While a question is open, a clear new request wins over waiting: drop
    // the question (cancelling any staged payment) and do the new thing.
    // Yes, no, a chosen name or a chosen amount are still read as answers.
    if (m.kind !== 'idle' && m.kind !== 'enter_pin' && this.isNewRequest(m, text, result)) {
      const payment = this.pendingPayment();
      if (payment) await this.api.cancel(payment.id).catch(() => undefined);
      this.set({ kind: 'idle' });
      return this.dispatch(result, false);
    }
    switch (m.kind) {
      case 'choose_amount':
        return this.chooseAmount(m.result, text, result);
      case 'choose_recipient':
        return this.chooseRecipient(m, text);
      case 'confirm_intent':
        return this.answer(text, (yes) => (yes ? this.dispatch(m.result, true) : this.cancelNow()));
      case 'speak_aloud':
        return this.answer(text, async (yes) => {
          if (!yes) {
            this.set({ kind: 'idle' });
            return this.say(PHRASES.aloudDeclined);
          }
          this.aloudAllowed = true;
          return this.speakAmounts(m.action);
        });
      case 'second_confirm':
        return this.answer(text, (yes) => (yes ? this.askPin(m.payment, true) : this.cancelNow()));
      case 'approve_helper':
        return this.answer(text, (yes) =>
          yes ? this.askPin(m.payment, m.payment.requires_second_confirm) : this.cancelNow()
        );
      case 'menu':
        return this.menu(text);
      case 'enter_pin':
        return this.say(PHRASES.enterPin);
      default:
        return this.dispatch(result, false);
    }
  }

  private isNewRequest(m: Mode, text: string, result: IntentResult): boolean {
    if (ANSWER_INTENTS.has(result.intent) || result.confidence < 0.7) return false;
    if (yesNo(text) !== null) return false;
    if (m.kind === 'choose_amount' && result.slots.amount_kobo !== null && m.result.slots.amount_candidates_kobo.includes(result.slots.amount_kobo)) {
      return false;
    }
    if (m.kind === 'menu' && /\b(one|two|three|1|2|3)\b/i.test(text)) return false;
    return true;
  }

  /** Start the read back and PIN step for a payment made on the Send screen. */
  review(payment: Payment) {
    this.startPayment(payment);
  }

  private async cancelNow() {
    const payment = this.pendingPayment();
    if (payment) await this.api.cancel(payment.id).catch(() => undefined);
    this.set({ kind: 'idle' });
    this.say(PHRASES.cancelled);
  }

  private async answer(text: string, then: (yes: boolean) => unknown) {
    const yes = yesNo(text);
    if (yes === null) return this.say(PHRASES.yesOrNo);
    await then(yes);
  }

  private async dispatch(result: IntentResult, confirmed: boolean) {
    if (result.intent === 'unknown') return this.notUnderstood(result.speech);
    this.misunderstood = 0;
    if (!confirmed && result.speech?.key === 'confirm_intent') {
      this.set({ kind: 'confirm_intent', result });
      return this.say(result.speech);
    }
    switch (result.intent) {
      case 'send_money':
        return this.sendMoney(result);
      case 'buy_airtime': {
        const amount = result.slots.amount_kobo;
        if (amount === null) return this.say(result.speech ?? PHRASES.airtimeHint);
        return this.startPayment(await this.api.createAirtime(amount, result.slots.network ?? 'mtn'));
      }
      case 'check_balance':
        return this.amounts({ kind: 'balance' });
      case 'last_transactions':
        return this.amounts({ kind: 'transactions', count: result.slots.count ?? 5 });
      case 'identify_note':
        return this.out.open('naira_eye');
      case 'count_money':
        return this.out.open('count');
      case 'check_message':
        return this.out.open('scam');
      case 'read_alert':
      case 'more_detail':
        return this.say(PHRASES.alertsOnPhone);
      case 'help':
        return this.showMenu();
      default:
        return result.speech ? this.say(result.speech) : this.notUnderstood(null);
    }
  }

  private async sendMoney(result: IntentResult) {
    const speech = result.speech;
    if (speech?.key === 'ask_amount_ambiguous' || speech?.key === 'ask_amount_several') {
      this.set({ kind: 'choose_amount', result });
      return this.say(speech);
    }
    if (speech?.key === 'recipient_choice' && result.slots.amount_kobo !== null) {
      this.set({ kind: 'choose_recipient', amount: result.slots.amount_kobo, matches: result.recipient_matches });
      return this.say(speech);
    }
    if (speech) {
      this.set({ kind: 'idle' });
      return this.say(speech);
    }
    const amount = result.slots.amount_kobo;
    if (amount === null) return this.say(PHRASES.sendHint);
    const { account_number, bank_code } = result.slots;
    if (account_number && bank_code) return this.startPayment(await this.api.createTransfer(account_number, bank_code, amount));
    if (result.recipient_matches.length === 1) {
      const match = result.recipient_matches[0];
      return this.startPayment(await this.api.createTransfer(match.account_number, match.bank_code, amount));
    }
    return this.say(PHRASES.sendHint);
  }

  private async chooseAmount(previous: IntentResult, text: string, result: IntentResult) {
    const options = previous.slots.amount_candidates_kobo;
    const spoken = result.slots.amount_kobo;
    const lowered = text.toLowerCase();
    let chosen: number | undefined;
    if (spoken !== null && options.includes(spoken)) chosen = spoken;
    else if (lowered.includes('first')) chosen = options[0];
    else if (lowered.includes('second') || lowered.includes('last')) chosen = options[options.length - 1];
    else if (lowered.includes('thousand') && options.length === 2) chosen = Math.max(...options);
    if (chosen === undefined) return this.say(PHRASES.chooseAgain);
    this.set({ kind: 'idle' });
    const resolved: IntentResult = {
      ...previous,
      speech: null,
      slots: { ...previous.slots, amount_kobo: chosen, amount_candidates_kobo: [chosen] }
    };
    if (resolved.recipient_matches.length > 1) {
      this.set({ kind: 'choose_recipient', amount: chosen, matches: resolved.recipient_matches });
      return this.say(PHRASES.chooseAgain);
    }
    return this.sendMoney(resolved);
  }

  private async chooseRecipient(m: { amount: number; matches: Beneficiary[] }, text: string) {
    const words = new Set(text.toLowerCase().split(/\W+/).filter((w) => w.length > 1));
    const picked = m.matches.filter((match) =>
      `${match.account_name} ${match.bank_name}`.toLowerCase().split(/\W+/).some((w) => words.has(w))
    );
    if (picked.length !== 1) return this.say(PHRASES.chooseAgain);
    this.set({ kind: 'idle' });
    const match = picked[0];
    return this.startPayment(await this.api.createTransfer(match.account_number, match.bank_code, m.amount));
  }

  private startPayment(payment: Payment) {
    this.say(payment.speech);
    if (payment.requires_second_confirm) {
      this.set({ kind: 'second_confirm', payment });
      if (payment.second_confirm_speech) this.say(payment.second_confirm_speech);
    } else {
      this.set({ kind: 'enter_pin', payment, second: false });
    }
  }

  private askPin(payment: Payment, second: boolean) {
    this.set({ kind: 'enter_pin', payment, second });
    this.say(PHRASES.enterPin);
  }

  // A browser cannot tell whether earphones are in, so it asks once per session.
  private async amounts(action: Amounts) {
    if (!this.aloudAllowed) {
      this.set({ kind: 'speak_aloud', action });
      return this.say(PHRASES.aloudAsk);
    }
    return this.speakAmounts(action);
  }

  private async speakAmounts(action: Amounts) {
    this.set({ kind: 'idle' });
    if (action.kind === 'balance') return this.say((await this.api.balance()).speech);
    const list = await this.api.transactions(action.count);
    this.say([list.speech.text, ...list.items.map((i) => i.speech.text)].join(' '));
  }

  private notUnderstood(speech: Speech | null) {
    this.misunderstood += 1;
    if (this.misunderstood >= 2) return this.showMenu();
    this.say(speech ?? PHRASES.generic);
  }

  private showMenu() {
    this.misunderstood = 0;
    this.set({ kind: 'menu' });
    this.say(PHRASES.menu);
  }

  private async menu(text: string) {
    const words = new Set(text.toLowerCase().split(/\W+/));
    this.set({ kind: 'idle' });
    if (['one', '1', 'first'].some((w) => words.has(w))) return this.amounts({ kind: 'balance' });
    if (['two', '2', 'second'].some((w) => words.has(w))) return this.say(PHRASES.sendHint);
    if (['three', '3', 'third'].some((w) => words.has(w))) return this.say(PHRASES.airtimeHint);
    return this.showMenu();
  }
}
