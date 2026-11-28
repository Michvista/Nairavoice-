<script lang="ts">
  import Icon from '$lib/icons/Icon.svelte';
  import type { Snippet } from 'svelte';
  import Skyline from './Skyline.svelte';

  let { title, subtitle, children }: { title: string; subtitle?: string; children?: Snippet } = $props();
</script>

<header class="band relative overflow-hidden rounded-b-[2rem] px-5 pb-16 pt-6">
  <Skyline />
  <div class="relative mx-auto max-w-xl">
    <p class="flex items-center gap-2 text-lg font-semibold">
      <span class="band-logo flex size-10 items-center justify-center rounded-full">
        <Icon name="logo" size={24} />
      </span>
      NairaVoice
    </p>
    <h1 class="mt-6 text-3xl font-bold leading-tight">{title}</h1>
    {#if subtitle}<p class="mt-1 text-lg">{subtitle}</p>{/if}
    {@render children?.()}
  </div>
</header>
