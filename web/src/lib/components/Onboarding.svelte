<!--
  First run, under three minutes with no sighted help: language, phone
  number, then a PIN entered twice. In the sandbox the sign in code comes
  back from the server, which stands in for the SMS Retriever API.
-->
<script lang="ts">
  import { ApiError, OfflineError, type Api } from '$lib/api';
  import Icon from '$lib/icons/Icon.svelte';
  import PinPad from './PinPad.svelte';

  let { api, say, ondone }: { api: Api; say: (text: string) => void; ondone: () => void } = $props();

  const languages = [
    { code: 'en', name: 'English' },
    { code: 'pcm', name: 'Pidgin' },
    { code: 'yo', name: 'Yorùbá' },
    { code: 'ha', name: 'Hausa' },
    { code: 'ig', name: 'Igbo' }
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

  async function failed(error: unknown) {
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
      if (user.pin_set) return ondone();
      step = 'pin';
      say('Choose a four digit PIN on the pad.');
    } catch (error) {
      await failed(error);
    } finally {
      busy = false;
    }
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
      ondone();
    } catch (error) {
      step = 'pin';
      await failed(error);
    }
  }
</script>

{#if step === 'language'}
  <section class="flex flex-col gap-3" aria-labelledby="language-title">
    <h2 id="language-title" class="sr-only">Choose your language</h2>
    {#each languages as option}
      <button
        type="button"
        class="min-h-20 rounded-2xl border-4 border-ink px-6 text-left text-3xl font-bold active:bg-ink active:text-paper"
        onclick={() => choose(option.code, option.name)}>{option.name}</button
      >
    {/each}
  </section>
{:else if step === 'phone'}
  <form class="flex flex-col gap-4" onsubmit={submitPhone}>
    <label for="phone" class="text-3xl font-bold">Your phone number</label>
    <input
      id="phone"
      bind:value={phone}
      inputmode="tel"
      autocomplete="tel"
      required
      minlength="11"
      placeholder="0803 000 0001"
      class="min-h-20 rounded-2xl border-4 border-ink bg-paper px-5 text-4xl tracking-widest placeholder:text-muted"
    />
    <p class="text-xl text-muted">Demo account: 0803 000 0001, PIN 1357.</p>
    <button
      type="submit"
      disabled={busy}
      class="flex min-h-20 items-center justify-center gap-3 rounded-2xl bg-ink text-3xl font-bold text-paper disabled:opacity-60"
    >
      <Icon name="check" size={36} />
      {busy ? 'Signing in' : 'Continue'}
    </button>
  </form>
{:else}
  <PinPad
    title={step === 'pin' ? 'Choose a four digit PIN' : 'Enter the same PIN again'}
    oncomplete={pinEntered}
    oncancel={() => (step = 'pin')}
  />
{/if}
