<script lang="ts">
  import '../app.css';
  import BottomNav from '$lib/components/BottomNav.svelte';
  import Onboarding from '$lib/components/Onboarding.svelte';
  import { prefs } from '$lib/prefs.svelte';
  import { session } from '$lib/session.svelte';
  import { onMount } from 'svelte';

  let { children } = $props();

  $effect(() => {
    // Re-apply whenever a preference changes.
    void [prefs.appearance, prefs.textSize, prefs.speechRate, prefs.haptics];
    prefs.apply();
  });

  onMount(async () => {
    await session.start();
    if (session.user?.pin_set) session.assistant.checkHelperRequests();
  });
</script>

<!-- Everything NairaVoice says is announced here for screen reader users. -->
<p class="sr-only" aria-live="polite" aria-atomic="true">{session.caption}</p>

{#if !session.ready}
  <main class="flex min-h-dvh items-center justify-center text-xl font-semibold text-muted">Loading</main>
{:else if !session.user || !session.user.pin_set}
  <Onboarding />
{:else}
  <main class="min-h-dvh pb-28">
    {@render children()}
  </main>
  <BottomNav />
{/if}
