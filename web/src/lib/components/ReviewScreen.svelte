<!--
  The one review step every payment goes through, started by voice on Home
  or by taps on Send: who, which bank, how much and the fee, in large text
  so a low vision user or a helper beside them can check it, then the PIN.
-->
<script lang="ts">
  import Icon from '$lib/icons/Icon.svelte';
  import { session } from '$lib/session.svelte';
  import { formatNaira, nairaToWords } from '$lib/words';
  import PinPad from './PinPad.svelte';

  const { assistant } = session;
  const mode = $derived(session.mode);
  const payment = $derived(
    mode.kind === 'enter_pin' || mode.kind === 'second_confirm' || mode.kind === 'approve_helper' ? mode.payment : null
  );
  const airtime = $derived(payment?.kind === 'airtime');
  const pairs = (n: string) => n.replace(/(\d{2})(?=\d)/g, '$1 ');
</script>

{#if payment}
  <main class="mx-auto flex min-h-dvh max-w-xl flex-col gap-5 px-5 pb-8 pt-6">
    <p class="text-sm font-semibold uppercase tracking-wide text-primary">
      {mode.kind === 'approve_helper' ? 'Your helper is asking' : 'Check before you approve'}
    </p>

    <section class="card overflow-hidden" aria-label="Payment details">
      <div class="band p-5">
        <p class="text-sm font-semibold uppercase tracking-wide opacity-90">{airtime ? 'Airtime' : 'You are sending'}</p>
        <p class="mt-1 text-5xl font-bold tracking-tight">{formatNaira(payment.amount_kobo)}</p>
        <p class="mt-1 opacity-90">{nairaToWords(Math.floor(payment.amount_kobo / 100))} naira</p>
      </div>
      <dl class="grid grid-cols-[auto_1fr] gap-x-4 gap-y-3 p-5 text-lg">
        <dt class="text-muted">To</dt>
        <dd class="text-xl font-bold">{payment.destination_name}</dd>
        {#if !airtime}
          <dt class="text-muted">Bank</dt>
          <dd class="font-semibold">{payment.destination_bank_name}</dd>
          <dt class="text-muted">Account</dt>
          <dd class="font-semibold tracking-wider">{pairs(payment.destination_account_number)}</dd>
        {/if}
        <dt class="text-muted">Fee</dt>
        <dd class="font-semibold">{formatNaira(payment.fee_kobo)}</dd>
        <dt class="text-muted">Total</dt>
        <dd class="font-bold">{formatNaira(payment.amount_kobo + payment.fee_kobo)}</dd>
      </dl>
      {#if payment.is_new_recipient && !airtime}
        <p class="mx-5 mb-5 flex items-center gap-2 rounded-2xl bg-soft p-3 font-semibold text-primary">
          <Icon name="shield" size={22} /> First payment to this account. Check the name.
        </p>
      {/if}
    </section>

    {#if mode.kind === 'second_confirm' || mode.kind === 'approve_helper'}
      <p class="text-lg font-medium">
        {mode.kind === 'approve_helper' ? 'Approve this request?' : 'This is above your own limit. Continue?'}
      </p>
      <div class="grid grid-cols-2 gap-3">
        <button type="button" class="min-h-16 rounded-full border-2 border-line text-lg font-semibold" onclick={() => assistant.answerTap(false)}>
          No, cancel
        </button>
        <button type="button" class="min-h-16 rounded-full bg-primary text-lg font-semibold text-on-primary" onclick={() => assistant.answerTap(true)}>
          {mode.kind === 'approve_helper' ? 'Approve' : 'Yes, continue'}
        </button>
      </div>
    {:else}
      <PinPad title="Enter your PIN to approve" hint="Your PIN is never spoken or shown." oncomplete={(pin) => assistant.pin(pin)} oncancel={() => assistant.cancel()} />
    {/if}
  </main>
{/if}
