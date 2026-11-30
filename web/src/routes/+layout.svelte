<script lang="ts">
  import '../app.css';
  import BottomNav from '$lib/components/BottomNav.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import Onboarding from '$lib/components/Onboarding.svelte';
  import ReviewScreen from '$lib/components/ReviewScreen.svelte';
  import { prefs } from '$lib/prefs.svelte';
  import { session } from '$lib/session.svelte';
  import { onMount } from 'svelte';

  let { children } = $props();

  $effect(() => {
    // Re-apply whenever a preference changes.
    void [prefs.appearance, prefs.textSize, prefs.speechRate, prefs.haptics, prefs.listening];
    prefs.apply();
  });

  // Browsers allow sound only after a tap or key press. Unlock on the first one.
  function unlockSound() {
    session.voice.unlock();
  }

  onMount(async () => {
    for (const type of ['click', 'touchend', 'keydown', 'pointerup']) {
      window.addEventListener(type, unlockSound, { capture: true, passive: true });
    }
    await session.start();
    if (session.user?.pin_set) session.assistant.checkHelperRequests();
  });
</script>

{#if session.ready && !session.soundOn}
  <!-- Above the bottom bar, so it never hides the header or its buttons. -->
  <button
    type="button"
    class="fixed inset-x-4 bottom-24 z-30 mx-auto flex min-h-14 max-w-md items-center justify-center gap-3 rounded-full bg-ink px-6 text-lg font-semibold text-page shadow-lg"
    onclick={unlockSound}
  >
    <Icon name="speaker" size={26} /> Tap to turn on sound
  </button>
{/if}

<!-- Everything NairaVoice says is announced here for screen reader users. -->
<p class="sr-only" aria-live="polite" aria-atomic="true">{session.caption}</p>

{#if !session.ready}
  <main class="flex min-h-dvh items-center justify-center text-xl font-semibold text-muted">Loading</main>
{:else if !session.user || !session.user.pin_set}
  <Onboarding />
{:else if ['enter_pin', 'second_confirm', 'approve_helper'].includes(session.mode.kind)}
  <!-- One review step for every payment, however it was started. -->
  <ReviewScreen />
{:else}
  <main class="min-h-dvh pb-28">
    {@render children()}
  </main>
  <BottomNav />
{/if}
