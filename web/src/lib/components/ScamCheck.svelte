<!-- Scam Guard: paste or share a message; the reason is always given in plain words. -->
<script lang="ts">
  import { ApiError, type Api } from '$lib/api';
  import Icon from '$lib/icons/Icon.svelte';
  import { buzz } from '$lib/voice';

  let { api, say }: { api: Api; say: (text: string) => void } = $props();
  let text = $state('');
  let risk = $state<string | null>(null);
  let verdict = $state('');

  $effect(() => {
    say('Paste the message, then press Check message.');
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

<form class="flex flex-col gap-4" onsubmit={check}>
  <div class="card flex flex-col gap-3 p-5">
    <label for="message" class="text-lg font-semibold">Paste the message</label>
    <textarea
      id="message"
      bind:value={text}
      required
      rows="6"
      class="rounded-2xl border-2 border-line bg-page p-4 text-lg placeholder:text-muted focus:border-primary"
      placeholder="Paste an SMS or WhatsApp message here"
    ></textarea>
    <button type="submit" class="flex min-h-14 items-center justify-center gap-2 rounded-full bg-primary text-lg font-semibold text-on-primary">
      <Icon name="shield" size={24} /> Check message
    </button>
  </div>
  {#if verdict}
    <div class="card flex gap-4 p-5 {risk === 'low' ? '' : 'ring-4 ring-danger'}" role="alert">
      <span class="flex size-12 shrink-0 items-center justify-center rounded-full {risk === 'low' ? 'bg-soft text-success' : 'bg-danger text-on-primary'}">
        <Icon name={risk === 'low' ? 'check' : 'shield'} size={26} />
      </span>
      <div>
        <p class="text-sm font-semibold uppercase tracking-wide {risk === 'low' ? 'text-success' : 'text-danger'}">
          {risk === 'low' ? 'No warning signs' : risk === 'high' ? 'High risk' : 'Be careful'}
        </p>
        <p class="text-lg font-medium leading-relaxed">{verdict}</p>
      </div>
    </div>
  {/if}
</form>
