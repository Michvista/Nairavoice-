<!--
  Naira Eye in the browser. Frames go to the server model two to three times
  a second; nothing is stored. The phone app runs the same model offline.
-->
<script lang="ts">
  import { ApiError, type Api } from '$lib/api';
  import Icon from '$lib/icons/Icon.svelte';
  import { FrameVoter } from '$lib/voter';
  import { buzz } from '$lib/voice';
  import { formatNaira, nairaToWords } from '$lib/words';
  import { onDestroy, onMount } from 'svelte';

  let { api, count, say, onclose }: { api: Api; count: boolean; say: (text: string) => void; onclose: () => void } = $props();

  let video: HTMLVideoElement;
  let stream: MediaStream | null = null;
  let timer: ReturnType<typeof setTimeout> | null = null;
  let stopped = false;
  let total = $state(0);
  let status = $state('Starting the camera');
  const voter = new FrameVoter();
  const canvas = document.createElement('canvas');
  const capitalise = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);

  // One distinct pattern per note: short pulses for small notes, long for big.
  const PATTERNS: Record<string, number[]> = {
    N5: [60], N10: [60, 120, 60], N20: [60, 120, 60, 120, 60], N50: [60, 120, 60, 120, 60, 120, 60],
    N100: [350], N200: [350, 120, 350], N500: [350, 120, 350, 120, 350], N1000: [350, 120, 350, 120, 350, 120, 350]
  };

  function grab(): Promise<Blob | null> {
    const width = 320;
    const height = Math.round((video.videoHeight / video.videoWidth) * width) || 240;
    canvas.width = width;
    canvas.height = height;
    canvas.getContext('2d')!.drawImage(video, 0, 0, width, height);
    return new Promise((resolve) => canvas.toBlob(resolve, 'image/jpeg', 0.8));
  }

  async function tick() {
    if (stopped) return;
    try {
      const frame = await grab();
      if (frame) {
        const result = await api.identifyNote(frame);
        const vote = voter.offer(result);
        if (vote.kind === 'note') {
          const naira = Number(vote.label.slice(1));
          buzz.pattern(PATTERNS[vote.label] ?? [60]);
          if (count) {
            total += naira;
            say(capitalise(`${nairaToWords(naira)} naira. Total ${nairaToWords(total)} naira.`));
          } else say(capitalise(`${nairaToWords(naira)} naira.`));
          status = `${formatNaira(naira * 100)}`;
        } else if (vote.kind === 'unsure') {
          say("I'm not sure. Turn the note over.");
          status = 'Not sure';
        }
      }
    } catch (error) {
      if (error instanceof ApiError && error.code === 'note_model_unavailable') {
        buzz.error();
        say(error.speech?.text ?? 'Note reading is not available right now.');
        status = 'Not available';
        return;
      }
    }
    timer = setTimeout(tick, 350);
  }

  onMount(async () => {
    try {
      stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment', width: 640 } });
      video.srcObject = stream;
      await video.play();
      status = 'Looking';
      say('Hold the note flat, twenty centimetres away.');
      tick();
    } catch {
      status = 'No camera';
      say('I need the camera to read notes.');
    }
  });

  onDestroy(() => {
    stopped = true;
    if (timer) clearTimeout(timer);
    stream?.getTracks().forEach((track) => track.stop());
  });

  function onkeydown(event: KeyboardEvent) {
    if (event.key === 'Escape') onclose();
  }
</script>

<svelte:window {onkeydown} />

<section class="flex flex-col gap-4" aria-label="Naira Eye camera">
  <div class="relative aspect-[3/4] overflow-hidden rounded-[2rem] bg-ink shadow-[var(--shadow-card)]">
    <!-- svelte-ignore a11y_media_has_caption -->
    <video bind:this={video} playsinline muted class="size-full object-cover" aria-hidden="true"></video>
    <div class="pointer-events-none absolute inset-8 rounded-3xl border-4 border-on-primary/80"></div>
    <p class="absolute inset-x-0 bottom-5 text-center text-sm font-semibold text-on-primary/90">Hold the note flat inside the frame</p>
  </div>
  <div class="card flex items-center justify-between gap-4 p-5" role="status" aria-live="polite">
    <div>
      <p class="text-sm font-semibold uppercase tracking-wide text-primary">{count ? 'Total counted' : 'Note'}</p>
      <p class="text-3xl font-bold">{count ? formatNaira(total * 100) : status}</p>
    </div>
    <span class="flex size-14 items-center justify-center rounded-full bg-soft text-primary"><Icon name="naira" size={30} /></span>
  </div>
  <button type="button" class="flex min-h-14 items-center justify-center gap-2 rounded-full bg-primary text-lg font-semibold text-on-primary" onclick={onclose}>
    <Icon name="check" size={24} /> Done
  </button>
</section>
