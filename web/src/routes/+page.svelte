<script lang="ts">
  import { goto } from '$app/navigation';
  import { ApiError, OfflineError } from '$lib/api';
  import PageHeader from '$lib/components/PageHeader.svelte';
  import PinPad from '$lib/components/PinPad.svelte';
  import Talk from '$lib/components/Talk.svelte';
  import Icon, { type IconName } from '$lib/icons/Icon.svelte';
  import { session } from '$lib/session.svelte';
  import { toPaddedWav } from '$lib/audio';
  import { prefs } from '$lib/prefs.svelte';
  import { BrowserListener, buzz, Recorder } from '$lib/voice';

  const { api, assistant, say } = session;
  const recorder = new Recorder();
  const listener = new BrowserListener();

  let recording = $state(false);
  let starting = false;
  let busy = $state(false);
  let typing = $state(false);
  let typed = $state('');
  let heard = $state('');
  const mock = $derived(session.health?.speech_provider === 'mock');
  const draft = $derived(session.health?.draft_prompts === true && ['yo', 'ha', 'ig'].includes(session.language));

  /**
   * How this device hears the user, best first: the server's Nigerian speech
   * provider, else the browser's own recognition, else typing.
   */
  type Hearing = 'server' | 'browser' | 'typing';
  const hearing = $derived.by<Hearing>(() => {
    const server = !mock && Recorder.supported();
    const browser = BrowserListener.supported();
    // Automatic: phones recognise English and Pidgin well but rarely Yoruba,
    // Hausa or Igbo, which YarnGPT is built for.
    const preferServer = prefs.listening === 'yarngpt' || (prefs.listening === 'auto' && ['yo', 'ha', 'ig'].includes(session.language));
    if (preferServer && server) return 'server';
    if (browser) return 'browser';
    return server ? 'server' : 'typing';
  });

  const hour = new Date().getHours();
  const greeting = hour < 12 ? 'Good morning' : hour < 17 ? 'Good afternoon' : 'Good evening';

  $effect(() => {
    if (!session.caption) say('Tap the big button and say what you need.');
  });

  const MIC_BLOCKED =
    'I cannot use the microphone. Allow the microphone for this site in your browser settings, or type instead.';

  async function startTalking() {
    if (recording || starting || busy) return;
    session.voice.unlock();
    session.voice.stop();
    heard = '';
    if (hearing === 'typing') {
      typing = true;
      return say('This browser cannot listen. Type what you want to say, then press Send.');
    }
    starting = true;
    try {
      if (hearing === 'server') {
        await recorder.start();
      } else {
        listener.start(session.language, {
          interim: (text) => (heard = text),
          done: (text) => finishBrowser(text),
          failed: (reason) => browserFailed(reason)
        });
      }
      recording = true;
      buzz.listening();
    } catch {
      recording = false;
      typing = true;
      say(MIC_BLOCKED);
    } finally {
      starting = false;
    }
  }

  async function stopTalking() {
    if (!recording) return;
    if (hearing === 'browser') {
      listener.stop(); // finishBrowser runs when recognition ends
      return;
    }
    recording = false;
    const audio = await recorder.stop();
    if (!audio) return say('I did not hear anything. Tap the button and speak.');
    busy = true;
    try {
      const command = await api.voiceCommand(await toPaddedWav(audio), session.language);
      heard = command.transcript.text;
      await assistant.heard(command.transcript.text, command.result);
    } catch (error) {
      buzz.error();
      if (error instanceof ApiError) say(error.speech?.text ?? 'Sorry, I did not get that.');
      else if (error instanceof OfflineError) say('No network. Please try again in a moment.');
    } finally {
      busy = false;
    }
  }

  async function finishBrowser(text: string) {
    recording = false;
    if (!text) return say('I did not hear anything. Tap the button and speak.');
    heard = text;
    await run(text);
  }

  function browserFailed(reason: string) {
    recording = false;
    buzz.error();
    if (reason === 'not-allowed' || reason === 'service-not-allowed') {
      typing = true;
      say(MIC_BLOCKED);
    } else if (reason === 'no-speech') say('I did not hear anything. Tap the button and speak.');
    else if (reason === 'network') say('Listening needs the internet. You can type instead.');
  }

  async function run(text: string) {
    busy = true;
    await assistant.typed(text, session.language);
    busy = false;
  }

  async function sendTyped(event: SubmitEvent) {
    event.preventDefault();
    const text = typed.trim();
    if (!text) return;
    typed = '';
    await run(text);
  }

  function onkeydown(event: KeyboardEvent) {
    if (session.mode.kind === 'enter_pin' || event.target instanceof HTMLInputElement) return;
    if (event.key === 'r') assistant.repeat();
    else if (event.key === 'e') goto('/eye');
    else if (event.key === 'Escape') assistant.cancel();
  }

  const actions: { icon: IconName; label: string; run: () => void }[] = [
    { icon: 'balance', label: 'Balance', run: () => run("What's my balance") },
    { icon: 'send', label: 'Send money', run: () => say('Tap the big button and say who and how much. For example: send two thousand to Bisi.') },
    { icon: 'airtime', label: 'Airtime', run: () => say('Tap the big button and say how much airtime. For example: buy five hundred airtime.') },
    { icon: 'repeat', label: 'History', run: () => run('Read my last five transactions') }
  ];
</script>

<svelte:window {onkeydown} />

{#if session.mode.kind === 'enter_pin'}
  <div class="mx-auto max-w-xl px-5 pt-8">
    <p class="card mb-6 p-5 text-lg font-medium leading-relaxed">{session.caption}</p>
    <PinPad title="Enter your PIN" hint="Your PIN is never spoken or shown." oncomplete={(pin) => assistant.pin(pin)} oncancel={() => assistant.cancel()} />
  </div>
{:else}
  <PageHeader guide="home" title={greeting} subtitle="What would you like to do?" />

  <div class="relative z-10 mx-auto -mt-10 flex max-w-xl flex-col gap-5 px-5">
    <section class="card relative p-5" aria-label="NairaVoice said">
      <p class="mb-1 flex items-center gap-2 text-sm font-semibold uppercase tracking-wide text-primary">
        <Icon name="speaker" size={18} /> NairaVoice
      </p>
      <p class="text-xl font-medium leading-relaxed">{session.caption}</p>
      <div class="mt-3 flex gap-2">
        <button type="button" class="flex min-h-11 items-center gap-2 rounded-full bg-soft px-4 font-semibold text-primary" onclick={() => assistant.repeat()}>
          <Icon name="repeat" size={20} /> Repeat
        </button>
        {#if session.mode.kind !== 'idle'}
          <button type="button" class="flex min-h-11 items-center gap-2 rounded-full bg-soft px-4 font-semibold text-primary" onclick={() => assistant.cancel()}>
            <Icon name="close" size={20} /> Cancel
          </button>
        {/if}
      </div>
    </section>

    {#if mock || draft}
      <p class="rounded-2xl bg-soft px-4 py-3 text-muted">
        {#if mock && hearing === 'browser'}Demo mode: your phone listens and speaks. Add a YarnGPT key for Nigerian voices.{/if}
        {#if mock && hearing === 'typing'}Demo mode: this browser cannot listen, so type instead.{/if}
        {#if draft}Replies in this language are unreviewed drafts.{/if}
      </p>
    {/if}

    <section class="card flex flex-col items-center gap-4 px-5 py-8">
      <Talk {recording} {busy} {heard} onstart={startTalking} onstop={stopTalking} />
      {#if typing}
        <form class="flex w-full gap-2" onsubmit={sendTyped}>
          <label for="typed" class="sr-only">Type what you want to say</label>
          <input
            id="typed"
            bind:value={typed}
            autocomplete="off"
            placeholder="Send two thousand to Bisi"
            class="min-h-14 min-w-0 flex-1 rounded-full border-2 border-line bg-page px-5 text-lg placeholder:text-muted focus:border-primary"
          />
          <button type="submit" disabled={busy} class="min-h-14 rounded-full bg-primary px-6 text-lg font-semibold text-on-primary">Send</button>
        </form>
      {:else}
        <button type="button" class="flex min-h-11 items-center gap-2 font-semibold text-primary" onclick={() => (typing = true)}>
          <Icon name="keyboard" size={22} /> Type instead
        </button>
      {/if}
    </section>

    <section aria-labelledby="actions-title">
      <h2 id="actions-title" class="mb-3 text-lg font-semibold">Quick actions</h2>
      <div class="grid grid-cols-4 gap-3">
        {#each actions as action}
          <button type="button" class="flex flex-col items-center gap-2 text-sm font-semibold" onclick={action.run}>
            <span class="flex size-16 items-center justify-center rounded-full bg-primary text-on-primary shadow-[0_6px_16px_rgb(61_47_217/0.25)]">
              <Icon name={action.icon} size={30} />
            </span>
            {action.label}
          </button>
        {/each}
      </div>
    </section>

    <section class="grid grid-cols-2 gap-3">
      <a href="/eye" class="card flex flex-col gap-3 p-4">
        <span class="flex size-12 items-center justify-center rounded-full bg-soft text-primary"><Icon name="eye" size={28} /></span>
        <span class="text-lg font-semibold leading-tight">Naira Eye</span>
        <span class="text-sm text-muted">Point the camera at a note</span>
      </a>
      <a href="/scam" class="card flex flex-col gap-3 p-4">
        <span class="flex size-12 items-center justify-center rounded-full bg-soft text-primary"><Icon name="shield" size={28} /></span>
        <span class="text-lg font-semibold leading-tight">Scam Guard</span>
        <span class="text-sm text-muted">Check a message before you reply</span>
      </a>
    </section>
  </div>
{/if}
