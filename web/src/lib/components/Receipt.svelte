<!-- The last finished payment, on screen as well as spoken. -->
<script lang="ts">
  import Icon from '$lib/icons/Icon.svelte';
  import { session } from '$lib/session.svelte';
  import { formatNaira } from '$lib/words';

  const receipt = $derived(session.receipt);
</script>

{#if receipt}
  <section class="card flex gap-4 p-5 ring-4 ring-success/30" role="status" aria-label="Payment done">
    <span class="flex size-12 shrink-0 items-center justify-center rounded-full bg-success text-on-primary"><Icon name="check" size={28} /></span>
    <div class="min-w-0 flex-1">
      <p class="text-sm font-semibold uppercase tracking-wide text-success">{receipt.kind === 'airtime' ? 'Airtime bought' : 'Sent'}</p>
      <p class="text-2xl font-bold">{formatNaira(receipt.amount_kobo)}</p>
      <p class="truncate font-medium">to {receipt.destination_name}</p>
      {#if receipt.balance_after_kobo !== null}
        <p class="text-muted">Balance now {formatNaira(receipt.balance_after_kobo)}</p>
      {/if}
    </div>
    <button type="button" class="flex size-11 shrink-0 items-center justify-center rounded-full text-muted" aria-label="Dismiss" onclick={() => (session.receipt = null)}>
      <Icon name="close" size={22} />
    </button>
  </section>
{/if}
