<script lang="ts">
  import { ApiError } from '$lib/api';
  import Choice from '$lib/components/Choice.svelte';
  import PageHeader from '$lib/components/PageHeader.svelte';
  import Switch from '$lib/components/Switch.svelte';
  import Icon, { type IconName } from '$lib/icons/Icon.svelte';
  import { prefs, type Appearance, type Listening, type TextSize } from '$lib/prefs.svelte';
  import { session } from '$lib/session.svelte';
  import { formatNaira } from '$lib/words';
  import { onMount } from 'svelte';

  const { api, say } = session;
  type Helper = { id: string; name: string; phone: string; daily_limit_kobo: number; scopes: string[] };
  let helper = $state<Helper | null>(null);

  onMount(async () => {
    helper = (await api.helpers().catch(() => []))[0] ?? null;
  });

  const languages = [
    { value: 'en', label: 'English' },
    { value: 'pcm', label: 'Pidgin' },
    { value: 'yo', label: 'Yorùbá' },
    { value: 'ha', label: 'Hausa' },
    { value: 'ig', label: 'Igbo' }
  ];

  async function setLanguage(code: string) {
    await api.setLanguage(code);
    await session.refreshUser();
    say(`Language changed to ${languages.find((l) => l.value === code)?.label}.`);
  }

  async function setAloud(value: boolean) {
    await api.setSpeakAloud(value);
    await session.refreshUser();
    say(value ? 'I will say amounts out loud.' : 'I will ask before saying amounts out loud.');
  }

  async function removeHelper() {
    if (!helper) return;
    try {
      const result = await api.removeHelper(helper.id);
      helper = null;
      say(result.speech?.text ?? 'Your helper has been removed.');
    } catch (error) {
      if (error instanceof ApiError) say(error.speech?.text ?? 'Something went wrong.');
    }
  }

</script>

<PageHeader guide="settings" title="Settings" subtitle="Make NairaVoice work your way" />

<div class="relative z-10 mx-auto -mt-10 flex max-w-xl flex-col gap-5 px-5">
  <section class="card flex items-center gap-4 p-5" aria-label="Account">
    <span class="flex size-14 items-center justify-center rounded-full bg-primary text-on-primary" aria-hidden="true">
      <Icon name="person" size={30} />
    </span>
    <div class="min-w-0 flex-1">
      <p class="text-lg font-semibold">Signed in</p>
      <p class="text-muted">Phone ending {session.user?.phone.slice(-4)}</p>
    </div>
    <button type="button" class="min-h-11 rounded-full border-2 border-line px-4 font-semibold" onclick={() => session.signOut()}>Sign out</button>
  </section>

  <section class="card flex flex-col gap-4 p-5" aria-labelledby="language-heading">
    <h2 id="language-heading" class="flex items-center gap-3 text-xl font-bold"><Icon name="language" size={26} class="text-primary" /> Language</h2>
    <Choice label="Language" options={languages} value={session.language} onchange={setLanguage} />
    {#if session.health?.draft_prompts && ['yo', 'ha', 'ig'].includes(session.language)}
      <p class="text-muted">Spoken replies in this language are unreviewed drafts, waiting for a native speaker to check them.</p>
    {/if}
  </section>

  <section class="card flex flex-col gap-5 p-5" aria-labelledby="speech-heading">
    <h2 id="speech-heading" class="flex items-center gap-3 text-xl font-bold"><Icon name="speaker" size={26} class="text-primary" /> Speech</h2>
    <Switch
      label="Say amounts out loud"
      description="Off: NairaVoice asks first, in case people are near you."
      checked={session.user?.speak_amounts_without_earphones ?? false}
      onchange={setAloud}
    />
    <div class="flex flex-col gap-2">
      <p class="flex items-center gap-2 text-lg font-semibold"><Icon name="speed" size={22} class="text-primary" /> Speaking speed</p>
      <Choice
        label="Speaking speed"
        options={[{ value: 0.8, label: 'Slow' }, { value: 1, label: 'Normal' }, { value: 1.25, label: 'Fast' }]}
        value={prefs.speechRate}
        onchange={(rate) => {
          prefs.speechRate = rate;
          say('This is how fast I will speak.');
        }}
      />
    </div>
    <p class="text-muted">
      Speaking voice: {session.health?.speech_provider === 'mock' ? 'this phone’s voice (demo mode)' : 'Nigerian voices from YarnGPT'}.
    </p>
    {#if session.health && session.health.speech_provider !== 'mock'}
      <div class="flex flex-col gap-2">
        <p class="flex items-center gap-2 text-lg font-semibold"><Icon name="mic" size={22} class="text-primary" /> Listening</p>
        <Choice
          label="Listening"
          options={[
            { value: 'auto', label: 'Automatic' },
            { value: 'phone', label: 'This phone' },
            { value: 'yarngpt', label: 'YarnGPT' }
          ] as { value: Listening; label: string }[]}
          value={prefs.listening}
          onchange={(value) => (prefs.listening = value)}
        />
        <p class="text-muted">Automatic uses this phone for English and Pidgin, and YarnGPT for Yorùbá, Hausa and Igbo.</p>
      </div>
    {/if}
  </section>

  <section class="card flex flex-col gap-5 p-5" aria-labelledby="display-heading">
    <h2 id="display-heading" class="flex items-center gap-3 text-xl font-bold"><Icon name="contrast" size={26} class="text-primary" /> Display</h2>
    <div class="flex flex-col gap-2">
      <p class="text-lg font-semibold">Colours</p>
      <Choice
        label="Colours"
        options={[
          { value: 'standard', label: 'Standard' },
          { value: 'yellow', label: 'Yellow on black' },
          { value: 'white', label: 'White on black' }
        ] as { value: Appearance; label: string }[]}
        value={prefs.appearance}
        onchange={(value) => (prefs.appearance = value)}
      />
      <p class="text-muted">Yellow on black and white on black are high contrast looks for low vision.</p>
    </div>
    <div class="flex flex-col gap-2">
      <p class="flex items-center gap-2 text-lg font-semibold"><Icon name="text" size={22} class="text-primary" /> Text size</p>
      <Choice
        label="Text size"
        options={[
          { value: 'normal', label: 'Normal' },
          { value: 'large', label: 'Large' },
          { value: 'larger', label: 'Larger' }
        ] as { value: TextSize; label: string }[]}
        value={prefs.textSize}
        onchange={(value) => (prefs.textSize = value)}
      />
    </div>
    <Switch label="Vibration" description="Short buzz: listening. Two: done. Long: warning." checked={prefs.haptics} onchange={(v) => (prefs.haptics = v)} />
  </section>

  <section class="card flex flex-col gap-4 p-5" aria-labelledby="helper-heading">
    <h2 id="helper-heading" class="flex items-center gap-3 text-xl font-bold"><Icon name="helper" size={26} class="text-primary" /> Trusted helper</h2>
    {#if helper}
      <div class="flex items-center justify-between gap-3 rounded-2xl bg-page p-4">
        <div>
          <p class="text-lg font-semibold">{helper.name}</p>
          <p class="text-muted">Up to {formatNaira(helper.daily_limit_kobo)} a day. Can ask, never approve.</p>
        </div>
        <button type="button" class="min-h-11 shrink-0 rounded-full bg-danger px-4 font-semibold text-on-primary" onclick={removeHelper}>Remove</button>
      </div>
    {:else}
      <p class="text-muted">No helper. To add one, go Home and say "Add a helper". You choose their daily limit and approve with your PIN.</p>
    {/if}
  </section>

  <a href="/help" class="card flex items-center gap-4 p-5">
    <span class="flex size-12 items-center justify-center rounded-full bg-soft text-primary"><Icon name="help" size={26} /></span>
    <span class="flex-1">
      <span class="block text-lg font-semibold">Everything NairaVoice can do</span>
      <span class="block text-muted">And how your money is protected</span>
    </span>
    <Icon name="chevron" size={22} class="text-primary" />
  </a>

  <section class="card p-5 text-muted" aria-label="About">
    <p class="font-semibold text-ink">NairaVoice {session.health?.version ?? ''}</p>
    <p>Sandbox bank: no real money moves. Keyboard: Space to talk, R to repeat, E for Naira Eye, Escape to cancel.</p>
  </section>
</div>
