// Typed client for the NairaVoice API. Money is always whole kobo.
import { read, write } from './storage';

export type Speech = { key: string; text: string; language: string; fallback: boolean; draft?: boolean };
export type User = {
  id: string;
  phone: string;
  language: string;
  pin_set: boolean;
  speak_amounts_without_earphones: boolean;
  second_confirm_limit_kobo: number;
};
export type Beneficiary = {
  id: string;
  nickname: string;
  account_number: string;
  bank_code: string;
  bank_name: string;
  account_name: string;
};
export type IntentResult = {
  intent: string;
  confidence: number;
  slots: {
    amount_kobo: number | null;
    amount_candidates_kobo: number[];
    recipient: string | null;
    account_number: string | null;
    bank_code: string | null;
    network: string | null;
    phone: string | null;
    count: number | null;
  };
  missing_slots: string[];
  needs_pin: boolean;
  recipient_matches: Beneficiary[];
  speech: Speech | null;
};
export type Payment = {
  id: string;
  kind: string;
  status: string;
  amount_kobo: number;
  fee_kobo: number;
  destination_name: string;
  destination_bank_name: string;
  destination_account_number: string;
  is_new_recipient: boolean;
  requires_second_confirm: boolean;
  requested_by_helper: boolean;
  balance_after_kobo: number | null;
  speech: Speech;
  second_confirm_speech: Speech | null;
};
export type Transaction = {
  reference: string;
  direction: 'debit' | 'credit';
  amount_kobo: number;
  counterparty: string;
  balance_after_kobo: number;
  posted_at: string;
  speech: Speech;
};
export type Account = {
  account_name: string;
  account_number: string;
  bank_code: string;
  bank_name: string;
  balance_kobo: number;
  provider: string;
  funding: { account_number: string; bank_name: string; account_name: string | null; note: string | null } | null;
};
export type Bank = { code: string; name: string };
export type NoteResult = { label: string; naira: number | null; confidence: number; confident: boolean; speech: Speech };
export type Health = { status: string; version: string; speech_provider: string; note_model: boolean; draft_prompts: boolean };

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    public speech: Speech | null
  ) {
    super(`${status} ${code}`);
  }
}

/** The server could not be reached at all. */
export class OfflineError extends Error {}

const TOKEN = 'nv_token';

export class Api {
  constructor(private base = '') {}

  get token(): string | null {
    return read(TOKEN);
  }

  set token(value: string | null) {
    write(TOKEN, value);
  }

  private async call<T>(method: string, path: string, body?: unknown): Promise<T> {
    const headers: Record<string, string> = {};
    if (this.token) headers.Authorization = `Bearer ${this.token}`;
    let payload: BodyInit | undefined;
    if (body instanceof FormData) payload = body;
    else if (body !== undefined) {
      headers['Content-Type'] = 'application/json';
      payload = JSON.stringify(body);
    }
    let response: Response;
    try {
      response = await fetch(this.base + path, { method, headers, body: payload });
    } catch {
      throw new OfflineError();
    }
    if (!response.ok) {
      const error = await response.json().catch(() => null);
      throw new ApiError(response.status, error?.code ?? `http_${response.status}`, error?.speech ?? null);
    }
    if (response.status === 204) return undefined as T;
    const type = response.headers.get('content-type') ?? '';
    return (type.includes('json') ? response.json() : response.blob()) as Promise<T>;
  }

  health = () => this.call<Health>('GET', '/healthz');
  requestOtp = (phone: string) => this.call<{ phone: string; sandbox_otp: string | null }>('POST', '/v1/auth/otp', { phone });

  async verify(phone: string, code: string) {
    const result = await this.call<{ token: string; user: User }>('POST', '/v1/auth/verify', { phone, code });
    this.token = result.token;
    return result;
  }

  async logout() {
    await this.call('POST', '/v1/auth/logout').catch(() => undefined);
    this.token = null;
  }

  me = () => this.call<User>('GET', '/v1/users/me');
  setLanguage = (language: string) => this.call<User>('PATCH', '/v1/users/me', { language });
  setSpeakAloud = (value: boolean) => this.call<User>('PATCH', '/v1/users/me', { speak_amounts_without_earphones: value });
  setPin = (pin: string) => this.call<void>('PUT', '/v1/users/me/pin', { pin });

  voiceCommand(audio: Blob, language?: string) {
    const form = new FormData();
    form.append('audio', audio, 'command');
    if (language) form.append('language', language);
    return this.call<{ transcript: { text: string }; result: IntentResult }>('POST', '/v1/voice/command', form);
  }

  parse = (text: string, language?: string) => this.call<IntentResult>('POST', '/v1/intent/parse', { text, language });
  synthesize = (text: string, language: string) => this.call<Blob>('POST', '/v1/speech/synthesize', { text, language });
  balance = () => this.call<{ balance_kobo: number; speech: Speech }>('GET', '/v1/accounts/me/balance');
  transactions = (limit: number) =>
    this.call<{ items: Transaction[]; speech: Speech }>('GET', `/v1/accounts/me/transactions?limit=${limit}`);
  account = () => this.call<Account>('GET', '/v1/accounts/me');
  banks = () => this.call<Bank[]>('GET', '/v1/banks');
  beneficiaries = () => this.call<Beneficiary[]>('GET', '/v1/beneficiaries');
  saveBeneficiary = (nickname: string, account_number: string, bank_code: string) =>
    this.call<Beneficiary>('POST', '/v1/beneficiaries', { nickname, account_number, bank_code });
  deleteBeneficiary = (id: string) => this.call<void>('DELETE', `/v1/beneficiaries/${id}`);
  enquiry = (account_number: string, bank_code: string) =>
    this.call<{ account_name: string; bank_name: string }>('POST', '/v1/transfers/enquiry', { account_number, bank_code });
  createTransfer = (account_number: string, bank_code: string, amount_kobo: number) =>
    this.call<Payment>('POST', '/v1/transfers', { account_number, bank_code, amount_kobo });
  createAirtime = (amount_kobo: number, network: string) => this.call<Payment>('POST', '/v1/airtime', { amount_kobo, network });
  confirm = (id: string, pin: string, second_confirmation: boolean) =>
    this.call<Payment>('POST', `/v1/transfers/${id}/confirm`, { pin, second_confirmation });
  cancel = (id: string) => this.call<Payment>('POST', `/v1/transfers/${id}/cancel`);
  pending = () => this.call<Payment[]>('GET', '/v1/transfers/pending');
  helpers = () =>
    this.call<{ id: string; name: string; phone: string; daily_limit_kobo: number; scopes: string[] }[]>('GET', '/v1/helpers');
  removeHelper = (id: string) => this.call<{ speech: Speech | null }>('DELETE', `/v1/helpers/${id}`);
  checkMessage = (text: string) => this.call<{ risk: string; speech: Speech }>('POST', '/v1/messages/check', { text });

  identifyNote(frame: Blob) {
    const form = new FormData();
    form.append('image', frame, 'frame.jpg');
    return this.call<NoteResult>('POST', '/v1/notes/identify', form);
  }
}
