<!--
  "How it works" for one page. A native modal dialog, so focus stays inside
  it, Escape closes it and screen readers announce it. Each step is read
  aloud as it appears. It opens by itself on the first visit to a page.
-->
<script lang="ts">
  import { GUIDES, type GuideKey } from '$lib/guides';
  import Icon from '$lib/icons/Icon.svelte';
  import { session } from '$lib/session.svelte';
  import { read, write } from '$lib/storage';
  import { onMount, tick } from 'svelte';

  let { page }: { page: GuideKey } = $props();

  const guide = $derived(GUIDES[page]);
  let dialog: HTMLDialogElement;
  let index = $state(0);
  const step = $derived(guide.steps[index]);
  const last = $derived(index === guide.steps.length - 1);
  const seenKey = $derived(`nv_guide_${page}`);

  function speak() {
    const examples = step.examples?.length ? ` For example: ${step.examples.join('. ')}.` : '';
    session.voice.speak(`${step.title}. ${step.body}${examples}`, 'en');
  }

  export async function open() {
    index = 0;
    dialog.showModal();
    await tick();
    speak();
  }

  function close() {
    write(seenKey, 'seen');
    session.voice.stop();
    dialog.close();
  }

  async function go(next: number) {
    index = next;
    await tick();
    speak();
  }

  onMount(() => {
    if (!read(seenKey)) setTimeout(open, 400);
  });

  function backdrop(event: MouseEvent) {
    if (event.target === dialog) close();
  }
</script>

<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_noninteractive_element_interactions -->
<dialog
  bind:this={dialog}
  aria-labelledby="guide-title"
  class="guide m-0 mt-auto w-full max-w-none bg-transparent p-0 text-ink backdrop:bg-ink/50 sm:m-auto sm:max-w-lg"
  onclose={() => write(seenKey, 'seen')}
  onclick={backdrop}
>
  <div class="card rounded-b-none p-6 pb-[calc(1.5rem+env(safe-area-inset-bottom))] sm:rounded-b-[1.5rem]">
    <div class="mb-4 flex items-start justify-between gap-4">
      <p id="guide-title" class="text-sm font-semibold uppercase tracking-wide text-primary">{guide.title}</p>
      <button type="button" class="-m-2 flex size-11 shrink-0 items-center justify-center rounded-full text-muted" aria-label="Close guide" onclick={close}>
        <Icon name="close" size={24} />
      </button>
    </div>

    <div class="flex flex-col items-center text-center" aria-live="polite">
      <div class="relative mb-5 flex size-28 items-center justify-center">
        <span class="absolute inset-0 rounded-full bg-soft"></span>
        <span class="absolute inset-3 rounded-full border-4 border-primary/15"></span>
        <span class="relative flex size-16 items-center justify-center rounded-full bg-primary text-on-primary">
          <Icon name={step.icon} size={34} />
        </span>
        <span class="absolute -right-1 -top-1 flex size-9 items-center justify-center rounded-full bg-ink text-sm font-bold text-page">
          {index + 1}
        </span>
      </div>
      <h2 class="text-2xl font-bold">{step.title}</h2>
      <p class="mt-2 text-lg leading-relaxed text-muted">{step.body}</p>
      {#if step.examples}
        <ul class="mt-4 flex flex-col gap-2" aria-label="Things you can say">
          {#each step.examples as example}
            <li class="rounded-full bg-soft px-4 py-2 font-medium text-primary">"{example}"</li>
          {/each}
        </ul>
      {/if}
    </div>

    <div class="mt-6 flex justify-center gap-2" aria-hidden="true">
      {#each guide.steps as _, i}
        <span class="h-2 rounded-full transition-all {i === index ? 'w-6 bg-primary' : 'w-2 bg-line'}"></span>
      {/each}
    </div>
    <p class="sr-only">Step {index + 1} of {guide.steps.length}</p>

    <div class="mt-6 grid grid-cols-2 gap-3">
      <button
        type="button"
        class="min-h-14 rounded-full border-2 border-line font-semibold disabled:opacity-40"
        disabled={index === 0}
        onclick={() => go(index - 1)}>Back</button
      >
      {#if last}
        <button type="button" class="min-h-14 rounded-full bg-primary font-semibold text-on-primary" onclick={close}>Got it</button>
      {:else}
        <button type="button" class="min-h-14 rounded-full bg-primary font-semibold text-on-primary" onclick={() => go(index + 1)}>Next</button>
      {/if}
    </div>
  </div>
</dialog>
