<script lang="ts">
  import { type Account, type Beneficiary, type Transaction } from '$lib/api';
  import PageHeader from '$lib/components/PageHeader.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { session } from '$lib/session.svelte';
  import { formatNaira } from '$lib/words';
  import { onMount } from 'svelte';

  const { api, say } = session;

  let account = $state<Account | null>(null);
  let history = $state<Transaction[]>([]);
  let contacts = $state<Beneficiary[]>([]);
  let showBalance = $state(false);
  let loading = $state(true);

  async function load() {
    try {
      [account, history, contacts] = await Promise.all([
        api.account(),
        api.transactions(20).then((r) => r.items),
        api.beneficiaries()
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

</script>

<PageHeader guide="account" title="Account" subtitle="Balance and history" />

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

  <a href="/contacts" class="card flex min-h-20 items-center gap-4 p-5">
    <span class="flex size-12 shrink-0 items-center justify-center rounded-full bg-soft text-primary"><Icon name="contacts" size={26} /></span>
    <span class="flex-1">
      <span class="block text-lg font-semibold">Contacts</span>
      <span class="block text-muted">{loading ? 'People you pay often' : `${contacts.length} saved. Add or remove people`}</span>
    </span>
    <Icon name="chevron" size={22} class="text-primary" />
  </a>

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
