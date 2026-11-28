<!--
  The voice orb. Two ways to use it, both always on:
  * press and hold, speak, let go;
  * tap once to start, speak, tap again to stop.
  A short press counts as a tap. Interruptions such as the microphone
  permission popup never end a recording by themselves.
  With a keyboard or screen reader, Space or Enter starts and stops.
-->
<script lang="ts">
  import Icon from '$lib/icons/Icon.svelte';

  let { recording, busy, heard = '', onstart, onstop }: { recording: boolean; busy: boolean; heard?: string; onstart: () => void; onstop: () => void } =
    $props();

  const HOLD_MS = 450;
  let pressedAt = 0;
  let startedByThisPress = false;

  function down(event: PointerEvent) {
    event.preventDefault();
    pressedAt = performance.now();
    startedByThisPress = !recording;
    if (!recording) onstart();
  }

  function up() {
    if (!pressedAt) return;
    const held = performance.now() - pressedAt;
    pressedAt = 0;
    // A long press that started recording ends it on release. A short press
    // that started recording keeps listening until the next tap.
    if (startedByThisPress) {
      if (held >= HOLD_MS) onstop();
    } else {
      onstop();
    }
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
    aria-label={recording ? 'Listening. Tap again when you finish.' : 'Talk. Tap, or press and hold, then speak.'}
    aria-pressed={recording}
    onpointerdown={down}
    onpointerup={up}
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
    {recording ? 'Listening, tap to finish' : busy ? 'Working' : 'Tap or hold to talk'}
  </p>
  {#if heard}
    <p class="max-w-sm text-center text-lg text-muted" aria-live="polite">Heard: "{heard}"</p>
  {/if}
</div>
