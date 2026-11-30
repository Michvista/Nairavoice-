<script lang="ts">
  import { ApiError, type Account, type Bank, type Beneficiary, type Transaction } from '$lib/api';
  import PageHeader from '$lib/components/PageHeader.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { session } from '$lib/session.svelte';
  import { formatNaira } from '$lib/words';
  import { onMount } from 'svelte';

  const { api, say } = session;

  let account = $state<Account | null>(null);
  let history = $state<Transaction[]>([]);
  let contacts = $state<Beneficiary[]>([]);
  let banks = $state<Bank[]>([]);
  let showBalance = $state(false);
  let loading = $state(true);
  let adding = $state(false);
  let form = $state({ nickname: '', account_number: '', bank_code: '' });
  let checkedName = $state('');
  let formError = $state('');

  async function load() {
    try {
      [account, history, contacts, banks] = await Promise.all([
        api.account(),
        api.transactions(20).then((r) => r.items),
        api.beneficiaries(),
        api.banks()
      ]);
    } finally {
      loading = false;
    }
  }

  onMount(load);

  function when(iso: string): string {
    const date = new Date(iso);
    const today = new Date();
    const time = date.toLocaleTimeString('en-NG', { hour: 'numeric', minute: '2-digit' });
    return date.toDateString() === today.toDateString()
      ? `Today, ${time}`
      : `${date.toLocaleDateString('en-NG', { day: 'numeric', month: 'short' })}, ${time}`;
  }

  async function hearBalance() {
    if (!session.assistant.aloudAllowed && !confirm('Say your balance out loud? People near you may hear it.')) return;
    say((await api.balance()).speech.text);
  }

  async function checkName() {
    checkedName = '';
    formError = '';
    if (form.account_number.length !== 10 || !form.bank_code) return;
    try {
      const result = await api.enquiry(form.account_number, form.bank_code);
      checkedName = result.account_name;
      say(`${result.account_name.toLowerCase()}, ${result.bank_name}.`);
    } catch (error) {
      formError = error instanceof ApiError ? (error.speech?.text ?? 'Account not found.') : 'Could not check the account.';
      say(formError);
    }
  }

  async function addContact(event: SubmitEvent) {
    event.preventDefault();
    try {
      const saved = await api.saveBeneficiary(form.nickname, form.account_number, form.bank_code);
      contacts = [...contacts.filter((c) => c.id !== saved.id), saved].sort((a, b) => a.nickname.localeCompare(b.nickname));
      say(`${saved.nickname} saved. You can now say: send money to ${saved.nickname}.`);
      form = { nickname: '', account_number: '', bank_code: '' };
      checkedName = '';
      adding = false;
    } catch (error) {
      formError = error instanceof ApiError ? (error.speech?.text ?? 'Could not save.') : 'Could not save.';
      say(formError);
    }
  }

  async function remove(contact: Beneficiary) {
    if (!confirm(`Remove ${contact.nickname} from your contacts?`)) return;
    await api.deleteBeneficiary(contact.id);
    contacts = contacts.filter((c) => c.id !== contact.id);
    say(`${contact.nickname} removed.`);
  }
</script>

<PageHeader guide="account" title="Account" subtitle="Balance, history and contacts" />

<div class="relative z-10 mx-auto -mt-10 flex max-w-xl flex-col gap-5 px-5">
  <section class="card overflow-hidden" aria-labelledby="balance-title">
    <div class="band relative p-5">
      <p id="balance-title" class="text-sm font-semibold uppercase tracking-wide opacity-90">Available balance</p>
      <p class="mt-1 text-4xl font-bold tracking-tight" aria-live="polite">
        {#if loading}Loading{:else if showBalance && account}{formatNaira(account.balance_kobo)}{:else}<span aria-label="Balance hidden">₦ • • • • •</span>{/if}
      </p>
      {#if account}<p class="mt-1 opacity-90">{account.account_name}</p>{/if}
    </div>
    <div class="grid grid-cols-2 gap-3 p-4">
      <button type="button" class="flex min-h-12 items-center justify-center gap-2 rounded-full bg-soft font-semibold text-primary" onclick={() => (showBalance = !showBalance)}>
        <Icon name={showBalance ? 'hide' : 'eye'} size={22} />
        {showBalance ? 'Hide' : 'Show'}
      </button>
      <button type="button" class="flex min-h-12 items-center justify-center gap-2 rounded-full bg-soft font-semibold text-primary" onclick={hearBalance}>
        <Icon name="speaker" size={22} /> Hear it
      </button>
    </div>
  </section>

  <section class="card p-5" aria-labelledby="history-title">
    <h2 id="history-title" class="mb-3 flex items-center gap-3 text-xl font-bold"><Icon name="repeat" size={24} class="text-primary" /> History</h2>
    {#if !loading && history.length === 0}
      <p class="text-muted">No payments yet. Your first transfer will appear here.</p>
    {/if}
    <ul class="flex flex-col divide-y divide-line">
      {#each history as tx}
        <li>
          <button type="button" class="flex w-full items-center gap-3 py-3 text-left" onclick={() => say(tx.speech.text)}>
            <span
              class="flex size-11 shrink-0 items-center justify-center rounded-full {tx.direction === 'credit' ? 'bg-soft text-success' : 'bg-soft text-primary'}"
              aria-hidden="true"
            >
              <Icon name={tx.direction === 'credit' ? 'plus' : 'send'} size={22} />
            </span>
            <span class="min-w-0 flex-1">
              <span class="block truncate font-semibold">{tx.counterparty}</span>
              <span class="block text-sm text-muted">{when(tx.posted_at)}</span>
            </span>
            <span class="font-semibold {tx.direction === 'credit' ? 'text-success' : 'text-ink'}">
              <span class="sr-only">{tx.direction === 'credit' ? 'Received' : 'Sent'}</span>
              {tx.direction === 'credit' ? '+' : '−'}{formatNaira(tx.amount_kobo)}
            </span>
          </button>
        </li>
      {/each}
    </ul>
  </section>

  <section class="card p-5" aria-labelledby="contacts-title">
    <div class="mb-3 flex items-center justify-between gap-3">
      <h2 id="contacts-title" class="flex items-center gap-3 text-xl font-bold"><Icon name="contacts" size={24} class="text-primary" /> Contacts</h2>
      {#if !adding}
        <button type="button" class="flex min-h-11 items-center gap-1 rounded-full bg-primary px-4 font-semibold text-on-primary" onclick={() => (adding = true)}>
          <Icon name="plus" size={20} /> Add
        </button>
      {/if}
    </div>

    {#if adding}
      <form class="mb-4 flex flex-col gap-3 rounded-2xl bg-page p-4" onsubmit={addContact}>
        <label class="flex flex-col gap-1 font-semibold">
          Name to say
          <input bind:value={form.nickname} required maxlength="64" placeholder="Mama Nkechi" class="min-h-12 rounded-xl border-2 border-line bg-card px-3 font-normal" />
        </label>
        <label class="flex flex-col gap-1 font-semibold">
          Bank
          <select bind:value={form.bank_code} required onchange={checkName} class="min-h-12 rounded-xl border-2 border-line bg-card px-3 font-normal">
            <option value="" disabled>Choose a bank</option>
            {#each banks as bank}<option value={bank.code}>{bank.name}</option>{/each}
          </select>
        </label>
        <label class="flex flex-col gap-1 font-semibold">
          Account number
          <input
            bind:value={form.account_number}
            required
            inputmode="numeric"
            pattern={'[0-9]{10}'}
            maxlength="10"
            oninput={checkName}
            placeholder="10 digits"
            class="min-h-12 rounded-xl border-2 border-line bg-card px-3 font-normal tracking-wider"
          />
        </label>
        {#if checkedName}
          <p class="flex items-center gap-2 font-semibold text-success" role="status"><Icon name="check" size={20} /> {checkedName}</p>
        {/if}
        {#if formError}<p class="font-semibold text-danger" role="alert">{formError}</p>{/if}
        <div class="grid grid-cols-2 gap-3">
          <button type="button" class="min-h-12 rounded-full border-2 border-line font-semibold" onclick={() => (adding = false)}>Cancel</button>
          <button type="submit" disabled={!checkedName} class="min-h-12 rounded-full bg-primary font-semibold text-on-primary disabled:opacity-50">Save</button>
        </div>
      </form>
    {/if}

    {#if !loading && contacts.length === 0}
      <p class="text-muted">No saved contacts yet.</p>
    {/if}
    <ul class="flex flex-col divide-y divide-line">
      {#each contacts as contact}
        <li class="flex items-center gap-3 py-3">
          <span class="flex size-11 shrink-0 items-center justify-center rounded-full bg-soft font-bold text-primary" aria-hidden="true">
            {contact.nickname.charAt(0).toUpperCase()}
          </span>
          <span class="min-w-0 flex-1">
            <span class="block font-semibold">{contact.nickname}</span>
            <span class="block truncate text-sm text-muted">{contact.account_name}, {contact.bank_name}</span>
          </span>
          <button type="button" class="flex size-11 items-center justify-center rounded-full text-muted" aria-label="Remove {contact.nickname}" onclick={() => remove(contact)}>
            <Icon name="close" size={20} />
          </button>
        </li>
      {/each}
    </ul>
  </section>

  {#if account}
    <section class="card flex flex-col gap-3 p-5" aria-labelledby="details-title">
      <h2 id="details-title" class="flex items-center gap-3 text-xl font-bold"><Icon name="wallet" size={24} class="text-primary" /> Account details</h2>
      <dl class="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2">
        <dt class="text-muted">Name</dt>
        <dd class="font-semibold">{account.account_name}</dd>
        <dt class="text-muted">Number</dt>
        <dd class="font-semibold tracking-wider">{account.account_number}</dd>
        <dt class="text-muted">Bank</dt>
        <dd class="font-semibold">{account.bank_name}</dd>
      </dl>
      {#if account.funding}
        <div class="mt-2 rounded-2xl bg-soft p-4">
          <p class="font-semibold text-primary">Add money</p>
          <p class="text-muted">Transfer to {account.funding.account_number}, {account.funding.bank_name}.</p>
          {#if account.funding.note}<p class="mt-1 text-sm text-muted">{account.funding.note}</p>{/if}
        </div>
      {/if}
      <p class="text-sm text-muted">
        {account.provider === 'flutterwave'
          ? 'NairaVoice wallet. Payments to other banks go through Flutterwave.'
          : 'Sandbox account: the money is pretend.'}
      </p>
    </section>
  {/if}
</div>
