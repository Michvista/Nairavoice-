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

  const features: { icon: IconName; name: string; what: string; say?: string }[] = [
    { icon: 'send', name: 'Talk to Pay', what: 'Send money by voice. The name as the bank holds it, the amount in words and the fee are read back, then you approve with your PIN.', say: 'Send two thousand to Bisi' },
    { icon: 'balance', name: 'Check balance', what: 'Hear your balance. NairaVoice asks before saying amounts out loud.', say: "What's my balance?" },
    { icon: 'airtime', name: 'Buy airtime', what: 'Top up any network for yourself, approved with your PIN.', say: 'Buy five hundred MTN airtime' },
    { icon: 'repeat', name: 'Last transactions', what: 'Hear your recent payments with who, how much and when.', say: 'Read my last five transactions' },
    { icon: 'eye', name: 'Naira Eye', what: 'Point the camera at a note to hear its value and feel its own vibration pattern. On the phone app it works offline.', say: 'What note is this?' },
    { icon: 'balance', name: 'Count my money', what: 'Show notes one after another and hear the running total.', say: 'Count my money' },
    { icon: 'alert', name: 'Read My Money', what: 'Bank SMS alerts read in plain words, on the phone app, so your messages never leave your phone.', say: 'Read my last alert' },
    { icon: 'shield', name: 'Scam Guard', what: 'Warns you when a message asks for your PIN, BVN or OTP, pushes a link, or promises a prize, and says why.', say: 'Is this message real?' },
    { icon: 'helper', name: 'Trusted Helper', what: 'Someone you choose can ask to send money for you, within your limit. Nothing moves until you approve with your PIN.', say: 'Add a helper' },
    { icon: 'language', name: 'Five languages', what: 'English, Pidgin, Yorùbá, Hausa and Igbo, with English numbers understood in every language.' },
    { icon: 'talk', name: 'Repeat, cancel, help', what: 'Ask for anything again, stop at any time, or hear a numbered menu.', say: 'Say that again' },
    { icon: 'auditor', name: 'Bank App Auditor', what: 'For banks: scores an Android banking app for screen reader problems and explains each fix.' }
  ];

  const safety = [
    'Your PIN is never spoken, shown or stored on the phone. It is checked on the server and three wrong tries lock it for ten minutes.',
    'Every payment is read back before you approve it. Voice alone can never move money.',
    'Amounts above your own limit need you to say yes as well as enter your PIN.',
    'Your voice is used only while you hold the button and is never stored.',
    'Removing your helper never needs a PIN, so you can do it at any time.'
  ];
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

  <section class="card flex flex-col gap-4 p-5" aria-labelledby="safety-heading">
    <h2 id="safety-heading" class="flex items-center gap-3 text-xl font-bold"><Icon name="lock" size={26} class="text-primary" /> How your money is protected</h2>
    <ul class="flex flex-col gap-3">
      {#each safety as line}
        <li class="flex gap-3"><Icon name="check" size={22} class="mt-0.5 shrink-0 text-success" /><span>{line}</span></li>
      {/each}
    </ul>
  </section>

  <section aria-labelledby="features-heading" class="flex flex-col gap-3">
    <h2 id="features-heading" class="text-xl font-bold">Everything NairaVoice can do</h2>
    {#each features as feature}
      <article class="card flex gap-4 p-5">
        <span class="flex size-12 shrink-0 items-center justify-center rounded-full bg-soft text-primary"><Icon name={feature.icon} size={26} /></span>
        <div>
          <h3 class="text-lg font-semibold">{feature.name}</h3>
          <p class="text-muted">{feature.what}</p>
          {#if feature.say}<p class="mt-2 font-medium text-primary">Say: "{feature.say}"</p>{/if}
        </div>
      </article>
    {/each}
  </section>

  <section class="card p-5 text-muted" aria-label="About">
    <p class="font-semibold text-ink">NairaVoice {session.health?.version ?? ''}</p>
    <p>Sandbox bank: no real money moves. Keyboard: Space to talk, R to repeat, E for Naira Eye, Escape to cancel.</p>
  </section>
</div>
