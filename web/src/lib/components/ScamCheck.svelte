<!-- Scam Guard: paste or share a message; the reason is always given in plain words. -->
<script lang="ts">
  import { ApiError, type Api } from '$lib/api';
  import Icon from '$lib/icons/Icon.svelte';
  import { buzz } from '$lib/voice';

  let { api, say, onclose }: { api: Api; say: (text: string) => void; onclose: () => void } = $props();
  let text = $state('');
  let risk = $state<string | null>(null);
  let verdict = $state('');

  $effect(() => {
    say('Paste the message, then press Check.');
  });

  async function check(event: SubmitEvent) {
    event.preventDefault();
    try {
      const result = await api.checkMessage(text);
      risk = result.risk;
      verdict = result.speech.text;
      if (result.risk !== 'low') buzz.error();
      say(verdict);
    } catch (error) {
      if (error instanceof ApiError) say(error.speech?.text ?? 'Something went wrong.');
    }
  }
</script>

<form class="flex h-full flex-col gap-4" onsubmit={check}>
  <label for="message" class="flex items-center gap-3 text-3xl font-bold">
    <Icon name="shield" size={40} /> Is this message real?
  </label>
  <textarea
    id="message"
    bind:value={text}
    required
    rows="6"
    class="flex-1 rounded-2xl border-4 border-ink bg-paper p-4 text-2xl"
    placeholder="Paste the SMS or WhatsApp message here"
  ></textarea>
  {#if verdict}
    <p
      class="rounded-2xl border-4 p-4 text-2xl font-bold {risk === 'low' ? 'border-ink' : 'border-danger text-danger'}"
      role="alert"
    >
      {verdict}
    </p>
  {/if}
  <div class="grid grid-cols-2 gap-3">
    <button type="button" class="min-h-20 rounded-2xl border-4 border-ink text-3xl font-bold" onclick={onclose}>Back</button>
    <button type="submit" class="min-h-20 rounded-2xl bg-ink text-3xl font-bold text-paper">Check</button>
  </div>
</form>
