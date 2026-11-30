<script lang="ts">
  import { ApiError, OfflineError, type Bank, type Beneficiary } from '$lib/api';
  import PageHeader from '$lib/components/PageHeader.svelte';
  import Receipt from '$lib/components/Receipt.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { session } from '$lib/session.svelte';
  import { formatNaira, nairaToWords } from '$lib/words';
  import { page } from '$app/state';
  import { onMount } from 'svelte';

  const { api, assistant, say } = session;
  type Tab = 'money' | 'airtime';
  type Recipient = { account_number: string; bank_code: string; account_name: string; bank_name: string };

  let tab = $state<Tab>('money');
  let contacts = $state<Beneficiary[]>([]);
  let banks = $state<Bank[]>([]);
  let recipient = $state<Recipient | null>(null);
  let someoneNew = $state(false);
  let newAccount = $state({ account_number: '', bank_code: '' });
  let checking = $state(false);
  let saveNew = $state(false);
  let newNickname = $state('');
  let naira = $state('');
  let network = $state('mtn');
  let busy = $state(false);
  let error = $state('');

  const amountKobo = $derived(Math.round(Number(naira.replace(/[^0-9.]/g, '')) * 100) || 0);
  const PRESETS = [500, 1000, 2000, 5000];
  const AIRTIME = [100, 200, 500, 1000];
  const NETWORKS = [
    { code: 'mtn', name: 'MTN' },
    { code: 'airtel', name: 'Airtel' },
    { code: 'glo', name: 'Glo' },
    { code: '9mobile', name: '9mobile' }
  ];

  // After a payment, start fresh and show what was sent.
  $effect(() => {
    if (session.receipt) {
      recipient = null;
      someoneNew = false;
      naira = '';
      saveNew = false;
      newNickname = '';
      newAccount = { account_number: '', bank_code: '' };
    }
  });

  onMount(async () => {
    [contacts, banks] = await Promise.all([api.beneficiaries(), api.banks()]);
    // Coming from the Contacts page: start with that person chosen.
    const chosen = contacts.find((c) => c.id === page.url.searchParams.get('to'));
    if (chosen) pick(chosen);
  });

  function fail(e: unknown) {
    error =
      e instanceof ApiError ? (e.speech?.text ?? 'Something went wrong.') : e instanceof OfflineError ? 'No network. Please try again.' : 'Something went wrong.';
    say(error);
  }

  function pick(contact: Beneficiary) {
    recipient = contact;
    someoneNew = false;
    say(`${contact.nickname}, ${contact.account_name.toLowerCase()}, ${contact.bank_name}. Now choose how much.`);
  }

  async function checkNew() {
    error = '';
    recipient = null;
    if (newAccount.account_number.length !== 10 || !newAccount.bank_code) return;
    checking = true;
    try {
      const found = await api.enquiry(newAccount.account_number, newAccount.bank_code);
      recipient = { ...newAccount, account_name: found.account_name, bank_name: found.bank_name };
      say(`${found.account_name.toLowerCase()}, ${found.bank_name}.`);
    } catch (e) {
      fail(e);
    } finally {
      checking = false;
    }
  }

  async function review() {
    error = '';
    if (amountKobo <= 0) return say('Choose how much first.');
    busy = true;
    try {
      if (tab === 'money' && recipient && someoneNew && saveNew && newNickname.trim()) {
        const saved = await api.saveBeneficiary(newNickname.trim(), recipient.account_number, recipient.bank_code);
        contacts = [...contacts.filter((c) => c.id !== saved.id), saved].sort((a, b) => a.nickname.localeCompare(b.nickname));
      }
      const payment =
        tab === 'money' && recipient
          ? await api.createTransfer(recipient.account_number, recipient.bank_code, amountKobo)
          : await api.createAirtime(amountKobo, network);
      // The same read back and PIN step as a spoken request.
      assistant.review(payment);
    } catch (e) {
      fail(e);
    } finally {
      busy = false;
    }
  }

  function switchTab(next: Tab) {
    tab = next;
    naira = '';
    error = '';
    say(next === 'money' ? 'Send money. Choose who to pay.' : 'Buy airtime. Choose the network and amount.');
  }
</script>

<PageHeader guide="send" title="Send" subtitle="Pay someone or buy airtime" />

<div class="relative z-10 mx-auto -mt-10 flex max-w-xl flex-col gap-5 px-5">
  <Receipt />
  <div class="card grid grid-cols-2 gap-1 p-1.5" role="tablist" aria-label="What to do">
    {#each [{ id: 'money', label: 'Send money', icon: 'send' }, { id: 'airtime', label: 'Airtime', icon: 'airtime' }] as const as item}
      <button
        type="button"
        role="tab"
        aria-selected={tab === item.id}
        class="flex min-h-14 items-center justify-center gap-2 rounded-[1.2rem] text-lg font-semibold {tab === item.id ? 'bg-primary text-on-primary' : 'text-muted'}"
        onclick={() => switchTab(item.id)}
      >
        <Icon name={item.icon} size={24} />
        {item.label}
      </button>
    {/each}
  </div>

  {#if tab === 'money'}
    <section class="card p-5" aria-labelledby="who-title">
      <div class="mb-3 flex items-center justify-between gap-3">
        <h2 id="who-title" class="text-xl font-bold">1. Who are you paying?</h2>
        <a href="/contacts" class="flex min-h-11 shrink-0 items-center gap-1 rounded-full px-3 font-semibold text-primary">
          <Icon name="contacts" size={20} /> Contacts
        </a>
      </div>
      {#if !someoneNew && contacts.length === 0}
        <p class="mb-3 text-muted">No saved contacts yet. Pay someone new below and tick "Save as a contact", or add people on the Contacts page.</p>
      {/if}
      {#if recipient && !someoneNew}
        <div class="flex items-center gap-3 rounded-2xl bg-soft p-4">
          <span class="flex size-12 items-center justify-center rounded-full bg-primary text-on-primary"><Icon name="person" size={26} /></span>
          <span class="min-w-0 flex-1">
            <span class="block text-lg font-bold">{recipient.account_name}</span>
            <span class="block text-muted">{recipient.bank_name}, {recipient.account_number}</span>
          </span>
          <button type="button" class="min-h-11 rounded-full px-3 font-semibold text-primary" onclick={() => (recipient = null)}>Change</button>
        </div>
      {:else}
        <ul class="flex flex-col gap-2">
          {#each contacts as contact}
            <li>
              <button type="button" class="flex w-full items-center gap-3 rounded-2xl border-2 border-line p-3 text-left active:bg-soft" onclick={() => pick(contact)}>
                <span class="flex size-12 shrink-0 items-center justify-center rounded-full bg-soft text-lg font-bold text-primary" aria-hidden="true">
                  {contact.nickname.charAt(0).toUpperCase()}
                </span>
                <span class="min-w-0 flex-1">
                  <span class="block text-lg font-semibold">{contact.nickname}</span>
                  <span class="block truncate text-muted">{contact.account_name}, {contact.bank_name}</span>
                </span>
                <Icon name="chevron" size={22} class="text-primary" />
              </button>
            </li>
          {/each}
          <li>
            <button
              type="button"
              class="flex w-full items-center gap-3 rounded-2xl border-2 border-dashed border-line p-3 text-left font-semibold text-primary"
              aria-expanded={someoneNew}
              onclick={() => (someoneNew = !someoneNew)}
            >
              <span class="flex size-12 items-center justify-center rounded-full bg-soft"><Icon name="plus" size={24} /></span>
              Someone new
            </button>
          </li>
        </ul>
        {#if someoneNew}
          <div class="mt-3 flex flex-col gap-3 rounded-2xl bg-page p-4">
            <label class="flex flex-col gap-1 font-semibold">
              Bank
              <select bind:value={newAccount.bank_code} onchange={checkNew} class="min-h-14 rounded-xl border-2 border-line bg-card px-3 text-lg font-normal">
                <option value="" disabled>Choose a bank</option>
                {#each banks as bank}<option value={bank.code}>{bank.name}</option>{/each}
              </select>
            </label>
            <label class="flex flex-col gap-1 font-semibold">
              Account number
              <input
                bind:value={newAccount.account_number}
                oninput={checkNew}
                inputmode="numeric"
                maxlength="10"
                placeholder="10 digits"
                class="min-h-14 rounded-xl border-2 border-line bg-card px-3 text-xl font-normal tracking-widest"
              />
            </label>
            {#if checking}<p class="text-muted" role="status">Checking the name with the bank</p>{/if}
            {#if recipient}
              <p class="flex items-center gap-2 text-lg font-bold text-success" role="status"><Icon name="check" size={22} /> {recipient.account_name}</p>
              <label class="flex min-h-12 items-center gap-3 text-lg font-semibold">
                <input type="checkbox" bind:checked={saveNew} class="size-6 accent-[var(--color-primary)]" />
                Save as a contact
              </label>
              {#if saveNew}
                <label class="flex flex-col gap-1 font-semibold">
                  Name you will say
                  <input bind:value={newNickname} maxlength="64" placeholder="Mama Nkechi" class="min-h-14 rounded-xl border-2 border-line bg-card px-3 text-lg font-normal" />
                </label>
              {/if}
            {/if}
          </div>
        {/if}
      {/if}
    </section>
  {:else}
    <section class="card p-5" aria-labelledby="network-title">
      <h2 id="network-title" class="mb-3 text-xl font-bold">1. Which network?</h2>
      <div class="grid grid-cols-4 gap-2" role="radiogroup" aria-label="Network">
        {#each NETWORKS as item}
          <button
            type="button"
            role="radio"
            aria-checked={network === item.code}
            class="min-h-14 rounded-2xl border-2 font-semibold {network === item.code ? 'border-primary bg-primary text-on-primary' : 'border-line'}"
            onclick={() => (network = item.code)}>{item.name}</button
          >
        {/each}
      </div>
      <p class="mt-3 text-muted">For your own line, {session.user?.phone}.</p>
    </section>
  {/if}

  {#if tab === 'airtime' || recipient}
    <section class="card p-5" aria-labelledby="amount-title">
      <h2 id="amount-title" class="mb-3 text-xl font-bold">2. How much?</h2>
      <div class="grid grid-cols-4 gap-2">
        {#each tab === 'money' ? PRESETS : AIRTIME as preset}
          <button
            type="button"
            class="min-h-14 rounded-2xl border-2 font-semibold {amountKobo === preset * 100 ? 'border-primary bg-primary text-on-primary' : 'border-line'}"
            onclick={() => (naira = String(preset))}>{formatNaira(preset * 100)}</button
          >
        {/each}
      </div>
      <label class="mt-3 flex items-center gap-2 rounded-2xl border-2 border-line bg-page px-4 focus-within:border-primary">
        <span class="text-2xl font-bold text-muted" aria-hidden="true">₦</span>
        <span class="sr-only">Amount in naira</span>
        <input bind:value={naira} inputmode="decimal" placeholder="Other amount" class="min-h-16 min-w-0 flex-1 bg-transparent text-3xl font-bold outline-none" />
      </label>
      {#if amountKobo > 0}
        <p class="mt-2 text-lg font-medium text-primary">{nairaToWords(Math.floor(amountKobo / 100))} naira</p>
      {/if}
    </section>

    {#if error}<p class="font-semibold text-danger" role="alert">{error}</p>{/if}

    <button
      type="button"
      disabled={busy || amountKobo <= 0}
      class="flex min-h-16 items-center justify-center gap-2 rounded-full bg-primary text-xl font-semibold text-on-primary disabled:opacity-50"
      onclick={review}
    >
      {busy ? 'Getting it ready' : 'Review'}
      <Icon name="chevron" size={24} />
    </button>
  {/if}
</div>
