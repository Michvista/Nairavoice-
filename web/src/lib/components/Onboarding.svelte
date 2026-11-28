<!--
  First run, under three minutes with no sighted help: language, phone
  number, then a PIN entered twice. In the sandbox the sign in code comes
  back from the server, standing in for the SMS Retriever API.
-->
<script lang="ts">
  import { ApiError, OfflineError } from '$lib/api';
  import Icon from '$lib/icons/Icon.svelte';
  import { session } from '$lib/session.svelte';
  import PinPad from './PinPad.svelte';
  import WelcomeArt from './WelcomeArt.svelte';

  const api = session.api;
  const say = session.say;
  const languages = [
    { code: 'en', name: 'English', native: 'Nigerian English' },
    { code: 'pcm', name: 'Pidgin', native: 'Naija' },
    { code: 'yo', name: 'Yoruba', native: 'Yorùbá' },
    { code: 'ha', name: 'Hausa', native: 'Harshen Hausa' },
    { code: 'ig', name: 'Igbo', native: 'Asụsụ Igbo' }
  ];

  let step = $state<'language' | 'phone' | 'pin' | 'confirm'>('language');
  let language = $state('en');
  let phone = $state('');
  let firstPin = '';
  let busy = $state(false);

  $effect(() => {
    say('Welcome to NairaVoice. Choose your language.');
  });

  function choose(code: string, name: string) {
    language = code;
    step = 'phone';
    say(`${name}. Now type your phone number.`);
  }

  function failed(error: unknown) {
    if (error instanceof ApiError) say(error.speech?.text ?? 'Something went wrong. Please try again.');
    else if (error instanceof OfflineError) say('No network. Please try again in a moment.');
    else throw error;
  }

  async function submitPhone(event: SubmitEvent) {
    event.preventDefault();
    busy = true;
    try {
      const otp = await api.requestOtp(phone);
      if (!otp.sandbox_otp) return say('Enter the code we sent by text message.');
      const { user } = await api.verify(phone, otp.sandbox_otp);
      await api.setLanguage(language);
      if (user.pin_set) return finish();
      step = 'pin';
      say('Choose a four digit PIN on the pad.');
    } catch (error) {
      failed(error);
    } finally {
      busy = false;
    }
  }

  async function finish() {
    await session.refreshUser();
    say('You are ready. Tap the big button and say what you need.');
  }

  async function pinEntered(pin: string) {
    if (step === 'pin') {
      firstPin = pin;
      step = 'confirm';
      return say('Enter the same PIN again.');
    }
    if (pin !== firstPin) {
      step = 'pin';
      return say('The two PINs were different. Let us try again.');
    }
    try {
      await api.setPin(pin);
      await finish();
    } catch (error) {
      step = 'pin';
      failed(error);
    }
  }
</script>

<main class="mx-auto flex min-h-dvh max-w-xl flex-col gap-6 px-5 py-8">
  <p class="flex items-center gap-2 text-lg font-semibold text-primary">
    <span class="flex size-10 items-center justify-center rounded-full bg-primary text-on-primary"><Icon name="logo" size={24} /></span>
    NairaVoice
  </p>

  {#if step === 'language'}
    <WelcomeArt />
    <div>
      <h1 class="text-3xl font-bold leading-tight">Welcome to <span class="text-primary">NairaVoice</span></h1>
      <p class="mt-2 text-lg text-muted">Your money, in your language, without asking anyone to read your screen.</p>
    </div>
    <section aria-labelledby="language-title" class="flex flex-col gap-3">
      <h2 id="language-title" class="text-lg font-semibold">Choose your language</h2>
      {#each languages as option}
        <button
          type="button"
          class="card flex min-h-18 items-center justify-between px-5 text-left active:scale-[0.99] active:bg-soft"
          onclick={() => choose(option.code, option.name)}
        >
          <span>
            <span class="block text-xl font-semibold">{option.name}</span>
            <span class="block text-muted">{option.native}</span>
          </span>
          <Icon name="chevron" size={24} class="text-primary" />
        </button>
      {/each}
    </section>
  {:else if step === 'phone'}
    <WelcomeArt />
    <form class="card flex flex-col gap-4 p-5" onsubmit={submitPhone}>
      <label for="phone" class="text-2xl font-bold">Your phone number</label>
      <input
        id="phone"
        bind:value={phone}
        inputmode="tel"
        autocomplete="tel"
        required
        minlength="11"
        placeholder="0803 000 0001"
        class="min-h-16 rounded-2xl border-2 border-line bg-page px-4 text-2xl tracking-wider placeholder:text-muted focus:border-primary"
      />
      <p class="text-muted">Demo account: 0803 000 0001, PIN 1357.</p>
      <button
        type="submit"
        disabled={busy}
        class="flex min-h-16 items-center justify-center gap-3 rounded-full bg-ink text-xl font-semibold text-page disabled:opacity-60"
      >
        {busy ? 'Signing in' : 'Continue with mobile number'}
      </button>
      <button type="button" class="min-h-12 font-semibold text-primary" onclick={() => (step = 'language')}>Change language</button>
    </form>
  {:else}
    <PinPad
      title={step === 'pin' ? 'Choose a four digit PIN' : 'Enter the same PIN again'}
      hint="Your PIN is never spoken or shown."
      oncomplete={pinEntered}
      oncancel={() => (step = 'pin')}
    />
  {/if}
</main>
