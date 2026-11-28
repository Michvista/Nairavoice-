<!--
  Fixed 3 by 4 PIN pad. Positions never move, each press ticks, and no digit
  is ever shown, spoken or exposed to a screen reader: it hears "2 of 4
  entered". Escape cancels. Physical number keys work too.
-->
<script lang="ts">
  import Icon from '$lib/icons/Icon.svelte';
  import { buzz } from '$lib/voice';

  let { title, oncomplete, oncancel }: { title: string; oncomplete: (pin: string) => void; oncancel: () => void } = $props();

  let digits = $state('');
  const keys = ['1', '2', '3', '4', '5', '6', '7', '8', '9', 'cancel', '0', 'delete'];

  function press(key: string) {
    buzz.tick();
    if (key === 'cancel') {
      digits = '';
      return oncancel();
    }
    if (key === 'delete') {
      digits = digits.slice(0, -1);
      return;
    }
    if (digits.length >= 4) return;
    digits += key;
    if (digits.length === 4) {
      const pin = digits;
      digits = '';
      oncomplete(pin);
    }
  }

  function onkeydown(event: KeyboardEvent) {
    if (/^[0-9]$/.test(event.key)) press(event.key);
    else if (event.key === 'Backspace') press('delete');
    else if (event.key === 'Escape') press('cancel');
    else return;
    event.preventDefault();
  }
</script>

<svelte:window {onkeydown} />

<section class="flex h-full flex-col gap-4" aria-label="PIN pad. Four digits. Digits are not read aloud.">
  <h2 class="text-3xl font-bold">{title}</h2>
  <div class="flex gap-4" role="status" aria-live="polite" aria-label="{digits.length} of 4 entered">
    {#each [0, 1, 2, 3] as i}
      <span class="size-6 rounded-full border-[3px] border-ink {i < digits.length ? 'bg-ink' : ''}"></span>
    {/each}
  </div>
  <div class="grid flex-1 grid-cols-3 gap-3">
    {#each keys as key}
      <button
        type="button"
        class="flex min-h-20 items-center justify-center rounded-2xl border-[3px] border-ink text-5xl font-bold active:bg-ink active:text-paper"
        aria-label={key === 'cancel' ? 'Cancel' : key === 'delete' ? 'Delete last digit' : key}
        onclick={() => press(key)}
      >
        {#if key === 'cancel'}
          <Icon name="close" size={40} />
        {:else if key === 'delete'}
          <Icon name="back" size={40} />
        {:else}
          {key}
        {/if}
      </button>
    {/each}
  </div>
</section>
