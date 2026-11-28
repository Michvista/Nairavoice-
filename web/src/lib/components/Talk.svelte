<!--
  One big hold to talk target. Press and hold with a finger or mouse; with a
  keyboard or screen reader, Space or Enter starts and the second press stops.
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

<button
  type="button"
  class="flex min-h-56 w-full touch-none select-none flex-col items-center justify-center gap-4 rounded-[2rem] border-[6px] border-ink text-4xl font-bold transition-colors
    {recording ? 'bg-ink text-paper' : 'bg-paper text-ink'}"
  aria-label={recording ? 'Listening. Release, or press again, when you finish.' : 'Hold to talk. Let go when you finish.'}
  aria-pressed={recording}
  onpointerdown={down}
  onpointerup={up}
  onpointercancel={up}
  onpointerleave={up}
  onkeydown={keydown}
  oncontextmenu={(event) => event.preventDefault()}
>
  <Icon name="talk" size={72} />
  <span>{recording ? 'LISTENING' : busy ? 'WORKING' : 'HOLD TO TALK'}</span>
</button>
