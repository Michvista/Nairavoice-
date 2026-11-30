<script lang="ts">
  import type { GuideKey } from '$lib/guides';
  import Icon from '$lib/icons/Icon.svelte';
  import type { Snippet } from 'svelte';
  import { session } from '$lib/session.svelte';
  import Guide from './Guide.svelte';
  import Skyline from './Skyline.svelte';

  let { title, subtitle, guide, children }: { title: string; subtitle?: string; guide?: GuideKey; children?: Snippet } = $props();
  let guideSheet = $state<ReturnType<typeof Guide>>();
  // Small chip instead of a banner: test money, or unreviewed language drafts.
  const demoLabel = $derived(
    session.health?.draft_prompts && ['yo', 'ha', 'ig'].includes(session.language)
      ? 'Draft voice'
      : session.user?.phone === '08030000001' || session.health?.speech_provider === 'mock'
        ? 'Demo'
        : 'Test money'
  );
</script>

<header class="band relative overflow-hidden rounded-b-[2rem] px-5 pb-16 pt-6">
  <Skyline />
  <div class="relative mx-auto max-w-xl">
    <div class="flex items-center justify-between gap-3">
      <p class="flex items-center gap-2 text-lg font-semibold">
        <span class="band-logo flex size-10 items-center justify-center rounded-full">
          <Icon name="logo" size={24} />
        </span>
        NairaVoice
        {#if demoLabel}
          <span class="rounded-full border border-current px-2 py-0.5 text-xs font-semibold uppercase tracking-wide opacity-90">{demoLabel}</span>
        {/if}
      </p>
      {#if guide}
        <button
          type="button"
          class="flex min-h-11 shrink-0 items-center gap-2 whitespace-nowrap rounded-full border-2 border-current px-4 font-semibold"
          aria-label="How it works"
          onclick={() => guideSheet?.open()}
        >
          <Icon name="help" size={22} /> Guide
        </button>
      {/if}
    </div>
    <h1 class="mt-6 text-3xl font-bold leading-tight">{title}</h1>
    {#if subtitle}<p class="mt-1 text-lg">{subtitle}</p>{/if}
    {@render children?.()}
  </div>
</header>

{#if guide}<Guide bind:this={guideSheet} page={guide} />{/if}
