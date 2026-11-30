import { describe, expect, it } from 'vitest';
import { ApiError, type Beneficiary, type IntentResult, type Payment } from './api';
import { Assistant, PHRASES, yesNo, type AssistantApi, type Panel } from './assistant';

const speech = (text: string, key = 'test') => ({ key, text, language: 'en', fallback: false });
const BISI_A: Beneficiary = { id: 'a', nickname: 'Bisi', account_number: '0234567891', bank_code: '058', bank_name: 'GTBank', account_name: 'BISI ADEYEMI' };
const BISI_O: Beneficiary = { id: 'o', nickname: 'Bisi', account_number: '8123456789', bank_code: '999992', bank_name: 'OPay', account_name: 'BISI OKAFOR' };

function intent(name: string, extra: Partial<IntentResult> & { amount?: number | null; candidates?: number[] } = {}): IntentResult {
  const amount = extra.amount ?? null;
  return {
    intent: name,
    confidence: 0.9,
    slots: {
      amount_kobo: amount,
      amount_candidates_kobo: extra.candidates ?? (amount === null ? [] : [amount]),
      recipient: null,
      account_number: null,
      bank_code: null,
      network: null,
      phone: null,
      count: null
    },
    missing_slots: [],
    needs_pin: false,
    recipient_matches: extra.recipient_matches ?? [],
    speech: extra.speech ?? null
  };
}

function setup(second = false) {
  const calls: string[] = [];
  const spoken: string[] = [];
  const panels: Panel[] = [];
  const payment = (status: string, text: string): Payment => ({
    id: 'p1', kind: 'transfer', status, amount_kobo: 200_000, fee_kobo: 1000, destination_name: 'BISI ADEYEMI',
    destination_bank_name: 'GTBank', destination_account_number: '0234567891', is_new_recipient: false,
    requires_second_confirm: second, requested_by_helper: false, balance_after_kobo: null,
    speech: speech(text), second_confirm_speech: second ? speech('Above your limit. Say yes to continue.') : null
  });
  let next = intent('unknown');
  const api: AssistantApi = {
    parse: async () => next,
    balance: async () => { calls.push('balance'); return { speech: speech('Your balance is fourteen thousand naira.') }; },
    transactions: async () => ({ items: [], speech: speech('No transactions.') }),
    createTransfer: async (a, _b, k) => { calls.push(`transfer:${a}:${k}`); return payment('pending', 'Send two thousand naira to BISI ADEYEMI. Enter your PIN.'); },
    createAirtime: async () => payment('pending', 'Buy airtime'),
    confirm: async (id, pin, s) => {
      calls.push(`confirm:${id}:${s}`);
      if (pin !== '1357') throw new ApiError(401, 'wrong_pin', speech('Wrong PIN. 2 tries left.'));
      return payment('completed', 'Done.');
    },
    cancel: async (id) => { calls.push(`cancel:${id}`); return payment('cancelled', ''); },
    pending: async () => []
  };
  const assistant = new Assistant(api, { say: (t) => spoken.push(t), buzz: () => {}, open: (p) => panels.push(p) });
  const say = (text: string, result: IntentResult) => { next = result; return assistant.typed(text); };
  return { assistant, calls, spoken, panels, say };
}

describe('assistant', () => {
  it('runs the demo journey with two people called Bisi', async () => {
    const { assistant, calls, spoken, say } = setup();
    await say('Send two thousand to Bisi', intent('send_money', { amount: 200_000, recipient_matches: [BISI_A, BISI_O], speech: speech('Which one?', 'recipient_choice') }));
    expect(assistant.mode.kind).toBe('choose_recipient');
    await say('Adeyemi', intent('unknown'));
    expect(calls.at(-1)).toBe('transfer:0234567891:200000');
    expect(assistant.mode.kind).toBe('enter_pin');
    await assistant.pin('1357');
    expect(calls.at(-1)).toBe('confirm:p1:false');
    expect(assistant.mode.kind).toBe('idle');
    expect(spoken.at(-1)).toBe('Done.');
  });

  it('keeps the PIN pad open after a wrong PIN', async () => {
    const { assistant, spoken, say } = setup();
    await say('Send 2k to Bisi', intent('send_money', { amount: 200_000, recipient_matches: [BISI_A] }));
    await assistant.pin('0000');
    expect(assistant.mode.kind).toBe('enter_pin');
    expect(spoken.at(-1)).toBe('Wrong PIN. 2 tries left.');
  });

  it('asks instead of guessing an ambiguous amount', async () => {
    const { assistant, calls, say } = setup();
    await say('Send one fifty to Bisi', intent('send_money', { candidates: [15_000, 15_000_000], recipient_matches: [BISI_A], speech: speech('Which?', 'ask_amount_ambiguous') }));
    expect(assistant.mode.kind).toBe('choose_amount');
    expect(calls.some((c) => c.startsWith('transfer'))).toBe(false);
    await say('one hundred and fifty thousand', intent('unknown', { amount: 15_000_000 }));
    expect(calls.at(-1)).toBe('transfer:0234567891:15000000');
  });

  it('needs a spoken yes above the limit, and no cancels', async () => {
    const { assistant, calls, spoken, say } = setup(true);
    await say('Send 50k to Bisi', intent('send_money', { amount: 5_000_000, recipient_matches: [BISI_A] }));
    expect(assistant.mode.kind).toBe('second_confirm');
    await say('no', intent('unknown'));
    expect(calls.at(-1)).toBe('cancel:p1');
    expect(spoken.at(-1)).toBe(PHRASES.cancelled);
  });

  it('asks before saying the balance out loud', async () => {
    const { assistant, calls, say } = setup();
    await say("What's my balance", intent('check_balance'));
    expect(assistant.mode.kind).toBe('speak_aloud');
    expect(calls).not.toContain('balance');
    await say('yes', intent('unknown'));
    expect(calls).toContain('balance');
    await say("What's my balance", intent('check_balance'));
    expect(calls.filter((c) => c === 'balance').length).toBe(2);
  });

  it('falls back to the menu after two misunderstandings', async () => {
    const { assistant, calls, say } = setup();
    await say('blah', intent('unknown'));
    await say('blah', intent('unknown'));
    expect(assistant.mode.kind).toBe('menu');
    assistant.aloudAllowed = true;
    await say('one', intent('unknown'));
    expect(calls.at(-1)).toBe('balance');
  });

  it('opens Naira Eye and Scam Guard', async () => {
    const { panels, say } = setup();
    await say('What note is this', intent('identify_note'));
    await say('Count my money', intent('count_money'));
    await say('Is this message real', intent('check_message'));
    expect(panels).toEqual(['naira_eye', 'count', 'scam']);
  });
});

describe('a new request while a question is open', () => {
  it('drops the earphone question and runs the new command', async () => {
    const { assistant, calls, say } = setup();
    await say("What's my balance", intent('check_balance'));
    expect(assistant.mode.kind).toBe('speak_aloud');
    await say('Send two thousand to Bisi', intent('send_money', { amount: 200_000, recipient_matches: [BISI_A] }));
    expect(calls.at(-1)).toBe('transfer:0234567891:200000');
    expect(assistant.mode.kind).toBe('enter_pin');
  });

  it('cancels a staged payment before running something else', async () => {
    const { assistant, calls, say } = setup(true);
    await say('Send 50k to Bisi', intent('send_money', { amount: 5_000_000, recipient_matches: [BISI_A] }));
    expect(assistant.mode.kind).toBe('second_confirm');
    assistant.aloudAllowed = true;
    await say("What's my balance", intent('check_balance'));
    expect(calls).toContain('cancel:p1');
    expect(calls.at(-1)).toBe('balance');
  });

  it('still reads yes, a name or an offered amount as the answer', async () => {
    const { assistant, calls, say } = setup();
    await say('Send one fifty to Bisi', intent('send_money', { candidates: [15_000, 15_000_000], recipient_matches: [BISI_A], speech: speech('Which?', 'ask_amount_ambiguous') }));
    await say('send one hundred and fifty thousand', intent('send_money', { amount: 15_000_000 }));
    expect(calls.at(-1)).toBe('transfer:0234567891:15000000');
    expect(assistant.mode.kind).toBe('enter_pin');
  });

  it('asks which amount when a sentence has several', async () => {
    const { assistant, say } = setup();
    await say('I have 5 friends, send 500 to Bisi', intent('send_money', { candidates: [500, 50_000], recipient_matches: [BISI_A], speech: speech('Which one?', 'ask_amount_several') }));
    expect(assistant.mode.kind).toBe('choose_amount');
  });

  it('accepts yes and no by tap', async () => {
    const { assistant, calls, say } = setup(true);
    await say('Send 50k to Bisi', intent('send_money', { amount: 5_000_000, recipient_matches: [BISI_A] }));
    await assistant.answerTap(true);
    expect(assistant.mode).toMatchObject({ kind: 'enter_pin', second: true });
    expect(calls.filter((c) => c.startsWith('cancel'))).toEqual([]);
  });
});

describe('yesNo', () => {
  it('reads answers in several languages', () => {
    expect(yesNo('Yes please')).toBe(true);
    expect(yesNo('Bẹẹni')).toBe(true);
    expect(yesNo('Mba')).toBe(false);
    expect(yesNo('yes no')).toBe(null);
  });
});
