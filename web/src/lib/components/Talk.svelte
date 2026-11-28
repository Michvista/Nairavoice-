<!--
  The voice orb: one large round hold to talk target. Press and hold with a
  finger or mouse; with a keyboard or screen reader, Space or Enter starts
  and a second press stops.
-->
<script lang="ts">
  import Icon from '$lib/icons/Icon.svelte';

  let { recording, busy, onstart, onstop }: { recording: boolean; busy: boolean; onstart: () => void; onstop: () => void } = $props();
  let pointerHeld = false;

  function down(event: PointerEvent) {
    event.preventDefault();
    pointerHeld = true;
    onstart();
  }

  function up() {
    if (!pointerHeld) return;
    pointerHeld = false;
    onstop();
  }

  function keydown(event: KeyboardEvent) {
    if (event.key !== ' ' && event.key !== 'Enter') return;
    event.preventDefault();
    if (event.repeat) return;
    if (recording) onstop();
    else onstart();
  }
</script>

<div class="flex flex-col items-center gap-4">
  <button
    type="button"
    class="relative flex size-44 touch-none select-none items-center justify-center rounded-full bg-primary text-on-primary shadow-[0_12px_32px_rgb(61_47_217/0.35)]"
    aria-label={recording ? 'Listening. Release, or press again, when you finish.' : 'Hold to talk. Let go when you finish.'}
    aria-pressed={recording}
    onpointerdown={down}
    onpointerup={up}
    onpointercancel={up}
    onpointerleave={up}
    onkeydown={keydown}
    oncontextmenu={(event) => event.preventDefault()}
  >
    {#if recording}
      <span class="listening-ring absolute inset-0 rounded-full bg-primary"></span>
      <span class="listening-ring absolute inset-0 rounded-full bg-primary [animation-delay:0.7s]"></span>
    {/if}
    <span class="absolute inset-3 rounded-full border-4 border-on-primary/25"></span>
    <Icon name="mic" size={72} class="relative" />
  </button>
  <p class="text-xl font-semibold" aria-hidden="true">
    {recording ? 'Listening' : busy ? 'Working' : 'Hold to talk'}
  </p>
</div>
