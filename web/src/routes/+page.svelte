<script lang="ts">
  import { Api, ApiError, OfflineError, type User } from '$lib/api';
  import { Assistant, type Mode, type Panel } from '$lib/assistant';
  import NairaEye from '$lib/components/NairaEye.svelte';
  import Onboarding from '$lib/components/Onboarding.svelte';
  import PinPad from '$lib/components/PinPad.svelte';
  import ScamCheck from '$lib/components/ScamCheck.svelte';
  import Talk from '$lib/components/Talk.svelte';
  import Icon, { type IconName } from '$lib/icons/Icon.svelte';
  import { read, write } from '$lib/storage';
  import { buzz, Recorder, Voice } from '$lib/voice';
  import { onMount } from 'svelte';

  const api = new Api();
  const voice = new Voice(api);
  const recorder = new Recorder();

  let user = $state<User | null>(null);
  let ready = $state(false);
  let caption = $state('');
  let mode = $state<Mode>({ kind: 'idle' });
  let panel = $state<Panel>('none');
  let recording = $state(false);
  let busy = $state(false);
  let typing = $state(false);
  let typed = $state('');
  let mockSpeech = $state(true);
  let draftSpeech = $state(false);
  let palette = $state(read('nv_palette') ?? 'yellow');

  const language = () => user?.language ?? 'en';

  function say(text: string) {
    caption = text;
    voice.speak(text, language());
  }

  const assistant = new Assistant(
    api,
    {
      say,
      buzz: (kind) => (kind === 'success' ? buzz.success() : buzz.error()),
      open: (next) => (panel = next)
    },
    () => (mode = assistant.mode)
  );

  $effect(() => {
    document.documentElement.dataset.palette = palette;
    write('nv_palette', palette);
  });

  onMount(async () => {
    try {
      const health = await api.health();
      mockSpeech = health.speech_provider === 'mock';
      voice.serverSpeech = !mockSpeech;
      draftSpeech = health.draft_prompts === true;
    } catch {
      /* the page still works; speech falls back to the browser */
    }
    if (api.token) {
      try {
        user = await api.me();
      } catch {
        api.token = null;
      }
    }
    ready = true;
    if (user?.pin_set) {
      say('Hold the button and say what you need.');
      assistant.checkHelperRequests();
    }
  });

  async function signedIn() {
    user = await api.me();
    say('You are ready. Hold the button and say what you need.');
  }

  async function startTalking() {
    if (mockSpeech || !Recorder.supported()) {
      typing = true;
      return say('Type what you want to say, then press Send.');
    }
    voice.stop();
    try {
      await recorder.start();
      recording = true;
      buzz.listening();
    } catch {
      say('I need the microphone to hear you. You can type instead.');
      typing = true;
    }
  }

  async function stopTalking() {
    if (!recording) return;
    recording = false;
    const audio = await recorder.stop();
    if (!audio) return;
    busy = true;
    try {
      const command = await api.voiceCommand(audio, language());
      await assistant.heard(command.transcript.text, command.result);
    } catch (error) {
      buzz.error();
      if (error instanceof ApiError) say(error.speech?.text ?? 'Sorry, I did not get that.');
      else if (error instanceof OfflineError) say('No network. Please try again in a moment.');
    } finally {
      busy = false;
    }
  }

  async function sendTyped(event: SubmitEvent) {
    event.preventDefault();
    if (!typed.trim()) return;
    busy = true;
    const text = typed;
    typed = '';
    await assistant.typed(text, language());
    busy = false;
  }

  async function quick(text: string) {
    busy = true;
    await assistant.typed(text, 'en');
    busy = false;
  }

  async function signOut() {
    await api.logout();
    user = null;
    caption = '';
  }

  function onkeydown(event: KeyboardEvent) {
    if (panel !== 'none' || mode.kind === 'enter_pin' || event.target instanceof HTMLInputElement || event.target instanceof HTMLTextAreaElement) return;
    if (event.key === 'r') assistant.repeat();
    else if (event.key === 'e') panel = 'naira_eye';
    else if (event.key === 'Escape') assistant.cancel();
  }

  const tiles: { icon: IconName; label: string; run: () => void }[] = [
    { icon: 'balance', label: 'Balance', run: () => quick("What's my balance") },
    { icon: 'send', label: 'Send money', run: () => say('Hold the button and say who and how much. For example: send two thousand to Bisi.') },
    { icon: 'eye', label: 'Naira Eye', run: () => (panel = 'naira_eye') },
    { icon: 'airtime', label: 'Airtime', run: () => say('Hold the button and say how much airtime. For example: buy five hundred airtime.') },
    { icon: 'shield', label: 'Scam Guard', run: () => (panel = 'scam') },
    { icon: 'repeat', label: 'Repeat', run: () => assistant.repeat() }
  ];
</script>

<svelte:window {onkeydown} />

<div class="mx-auto flex min-h-dvh max-w-2xl flex-col gap-5 px-4 pb-6 pt-4">
  <header class="flex items-center justify-between gap-3">
    <h1 class="flex items-center gap-2 text-3xl font-bold">
      <Icon name="logo" size={40} /> NairaVoice
    </h1>
    <div class="flex gap-2">
      <button
        type="button"
        class="flex size-14 items-center justify-center rounded-2xl border-[3px] border-ink"
        aria-label={palette === 'yellow' ? 'Switch to white on black' : 'Switch to yellow on black'}
        onclick={() => (palette = palette === 'yellow' ? 'white' : 'yellow')}
      >
        <Icon name="contrast" size={30} />
      </button>
      {#if user}
        <button type="button" class="min-h-14 whitespace-nowrap rounded-2xl border-[3px] border-ink px-4 text-xl font-bold" onclick={signOut}>Sign out</button>
      {/if}
    </div>
  </header>

  {#if mockSpeech || draftSpeech}
    <p class="rounded-2xl border-2 border-muted px-4 py-2 text-lg text-muted">
      {#if mockSpeech}Demo mode: type instead of speaking. Spoken replies use your browser's voice.{/if}
      {#if draftSpeech}Yoruba, Hausa and Igbo replies are unreviewed drafts.{/if}
    </p>
  {/if}

  <p class="min-h-28 text-3xl font-bold leading-snug" aria-live="polite" aria-atomic="true">
    <span class="sr-only">NairaVoice said: </span>{caption}
  </p>

  {#if !ready}
    <p class="text-2xl">Loading</p>
  {:else if !user || !user.pin_set}
    <Onboarding {api} {say} ondone={signedIn} />
  {:else if mode.kind === 'enter_pin'}
    <div class="flex-1">
      <PinPad title="Enter your PIN" oncomplete={(pin) => assistant.pin(pin)} oncancel={() => assistant.cancel()} />
    </div>
  {:else if panel === 'naira_eye' || panel === 'count'}
    <div class="flex-1">
      <NairaEye {api} {say} count={panel === 'count'} onclose={() => (panel = 'none')} />
    </div>
  {:else if panel === 'scam'}
    <div class="flex-1">
      <ScamCheck {api} {say} onclose={() => (panel = 'none')} />
    </div>
  {:else}
    {#if typing}
      <form class="flex gap-3" onsubmit={sendTyped}>
        <label for="typed" class="sr-only">Type what you want to say</label>
        <input
          id="typed"
          bind:value={typed}
          autocomplete="off"
          placeholder="Send two thousand to Bisi"
          class="min-h-16 min-w-0 flex-1 rounded-2xl border-4 border-ink bg-paper px-4 text-2xl placeholder:text-muted"
        />
        <button type="submit" class="min-h-16 rounded-2xl bg-ink px-5 text-2xl font-bold text-paper" disabled={busy}>Send</button>
      </form>
    {/if}

    <Talk {recording} {busy} onstart={startTalking} onstop={stopTalking} />

    <nav aria-label="Quick actions" class="grid grid-cols-2 gap-3 sm:grid-cols-3">
      {#each tiles as tile}
        <button
          type="button"
          class="flex min-h-28 flex-col items-center justify-center gap-2 rounded-2xl border-4 border-ink text-2xl font-bold active:bg-ink active:text-paper"
          onclick={tile.run}
        >
          <Icon name={tile.icon} size={48} />
          {tile.label}
        </button>
      {/each}
    </nav>

    <div class="flex flex-wrap gap-3">
      {#if !typing}
        <button type="button" class="flex min-h-14 items-center gap-2 rounded-2xl border-[3px] border-ink px-4 text-xl font-bold" onclick={() => (typing = true)}>
          <Icon name="keyboard" size={28} /> Type instead
        </button>
      {/if}
      {#if mode.kind !== 'idle'}
        <button type="button" class="flex min-h-14 items-center gap-2 rounded-2xl border-[3px] border-ink px-4 text-xl font-bold" onclick={() => assistant.cancel()}>
          <Icon name="close" size={28} /> Cancel
        </button>
      {/if}
    </div>
  {/if}
</div>
