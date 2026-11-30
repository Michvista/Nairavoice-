<!--
  NairaVoice icon set. Drawn for this app on a 32 unit grid with a heavy
  2.75 stroke and round joins, so every icon stays legible at large sizes on
  black for low vision users. The naira sign is part of the language: it sits
  in the Naira Eye pupil, the alert bubble and the send note.
  Icons are decorative by default; pass `label` when an icon stands alone.
-->
<script lang="ts" module>
  export type IconName =
    | 'logo'
    | 'talk'
    | 'eye'
    | 'send'
    | 'balance'
    | 'airtime'
    | 'shield'
    | 'alert'
    | 'helper'
    | 'pin'
    | 'repeat'
    | 'back'
    | 'close'
    | 'check'
    | 'keyboard'
    | 'contrast'
    | 'naira'
    | 'home'
    | 'settings'
    | 'mic'
    | 'language'
    | 'text'
    | 'speed'
    | 'vibrate'
    | 'speaker'
    | 'lock'
    | 'auditor'
    | 'chevron'
    | 'person'
    | 'help'
    | 'wallet'
    | 'plus'
    | 'contacts'
    | 'hide';

  type Shape = { strokes?: string[]; fills?: string[]; dots?: [number, number, number][] };

  // Small naira sign, reused inside other icons. Centre (cx, cy), height h.
  function naira(cx: number, cy: number, h: number): string[] {
    const w = h * 0.62;
    const x0 = cx - w / 2;
    const x1 = cx + w / 2;
    const y0 = cy - h / 2;
    const y1 = cy + h / 2;
    return [
      `M${x0} ${y1}V${y0}L${x1} ${y1}V${y0}`,
      `M${x0 - h * 0.22} ${cy - h * 0.14}H${x1 + h * 0.22}`,
      `M${x0 - h * 0.22} ${cy + h * 0.16}H${x1 + h * 0.22}`
    ];
  }

  export const SHAPES: Record<IconName, Shape> = {
    logo: {
      fills: ['M6 26V6h4.2l8.3 12.5V6h4.2v20h-4.2L10.2 13.5V26z', 'M24.5 11h2.4v10h-2.4zM28.4 13.5h2.4v5h-2.4z']
    },
    // A speech bubble carrying a voice level: hold to talk.
    talk: {
      strokes: ['M7 6h18a4 4 0 0 1 4 4v9a4 4 0 0 1-4 4H15l-7 5v-5H7a4 4 0 0 1-4-4v-9a4 4 0 0 1 4-4z', 'M10.5 13v3', 'M14 11v7', 'M17.5 12v5', 'M21 14v1']
    },
    // Naira Eye: an eye whose pupil is the naira sign.
    eye: {
      strokes: ['M2 16c3-6 8-9.5 14-9.5S27 10 30 16c-3 6-8 9.5-14 9.5S5 22 2 16z', 'M16 10.2a5.8 5.8 0 1 0 0 11.6a5.8 5.8 0 1 0 0-11.6z', ...naira(16, 16, 6)]
    },
    // A banknote leaving: send money.
    send: {
      strokes: ['M3.5 9.5h16a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-16a2 2 0 0 1-2-2v-9a2 2 0 0 1 2-2z', ...naira(11.5, 16, 6), 'M24 16h6.5', 'M27 12.5l3.5 3.5l-3.5 3.5']
    },
    // Notes stacked into a pile: balance.
    balance: {
      strokes: ['M5 20.5h22a1.5 1.5 0 0 1 1.5 1.5v4a1.5 1.5 0 0 1-1.5 1.5H5A1.5 1.5 0 0 1 3.5 26v-4A1.5 1.5 0 0 1 5 20.5z', 'M7 14.5h18', 'M9 8.5h14', 'M5 14.5v6M27 14.5v6M7 8.5v6M25 8.5v6'],
      dots: [[16, 24, 1.6]]
    },
    // A phone filling with signal: airtime.
    airtime: {
      strokes: ['M11 3h10a3 3 0 0 1 3 3v20a3 3 0 0 1-3 3H11a3 3 0 0 1-3-3V6a3 3 0 0 1 3-3z', 'M12.5 21.5v2', 'M16 18.5v5', 'M19.5 15v8.5', 'M14 7h4']
    },
    // Scam Guard: a shield with a warning mark.
    shield: {
      strokes: ['M16 3l11 4v8.5c0 6.8-4.6 11.8-11 13.5C9.6 27.3 5 22.3 5 15.5V7z', 'M16 10v7.5'],
      dots: [[16, 22, 1.8]]
    },
    // A text message with the naira sign: bank alert.
    alert: {
      strokes: ['M6 5h20a3 3 0 0 1 3 3v12a3 3 0 0 1-3 3h-9l-6 5v-5H6a3 3 0 0 1-3-3V8a3 3 0 0 1 3-3z', ...naira(16, 14, 8)]
    },
    // Trusted helper: one person supporting another, linked.
    helper: {
      strokes: ['M11 4.5a4 4 0 1 0 0 8a4 4 0 1 0 0-8z', 'M3 26c0-5 3.6-8.5 8-8.5s8 3.5 8 8.5', 'M23 9a3.2 3.2 0 1 0 0 6.4a3.2 3.2 0 1 0 0-6.4z', 'M20.5 19c.8-.3 1.6-.5 2.5-.5c3.6 0 6 2.8 6 7'],
    },
    // PIN pad: a fixed 3 by 3 grid with one key pressed.
    pin: {
      dots: [
        [8, 8, 2.2], [16, 8, 2.2], [24, 8, 2.2],
        [8, 16, 2.2], [16, 16, 3.6], [24, 16, 2.2],
        [8, 24, 2.2], [16, 24, 2.2], [24, 24, 2.2]
      ]
    },
    repeat: { strokes: ['M26.5 16a10.5 10.5 0 1 1-3.1-7.4', 'M26 4.5v5.5h-5.5'] },
    back: { strokes: ['M20 5L9 16l11 11'] },
    close: { strokes: ['M7.5 7.5l17 17', 'M24.5 7.5l-17 17'] },
    check: { strokes: ['M5.5 17l6.5 6.5L26.5 8.5'] },
    keyboard: {
      strokes: ['M4 9h24a2 2 0 0 1 2 2v11a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V11a2 2 0 0 1 2-2z', 'M9 19.5h14'],
      dots: [[7.5, 14, 1.4], [12.5, 14, 1.4], [17.5, 14, 1.4], [22.5, 14, 1.4]]
    },
    // Palette switch: half filled circle.
    contrast: {
      strokes: ['M16 4a12 12 0 1 0 0 24a12 12 0 1 0 0-24z'],
      fills: ['M16 4a12 12 0 0 1 0 24z']
    },
    naira: { strokes: naira(16, 16, 22) },
    // A house whose door is the naira sign: home.
    home: { strokes: ['M4 14.5L16 4l12 10.5', 'M7 12.5V27h18V12.5', ...naira(16, 20.5, 7)] },
    // Settings: three sliders, the shape of a mixing desk, not a gear.
    settings: {
      strokes: ['M5 8h22', 'M5 16h22', 'M5 24h22'],
      dots: [[11, 8, 3.2], [21, 16, 3.2], [14, 24, 3.2]]
    },
    // The voice orb's microphone, with a speech level inside the capsule.
    mic: { strokes: ['M16 3.5a4.5 4.5 0 0 1 4.5 4.5v7a4.5 4.5 0 0 1-9 0V8A4.5 4.5 0 0 1 16 3.5z', 'M7.5 14.5a8.5 8.5 0 0 0 17 0', 'M16 23v5', 'M11.5 28h9'] },
    // Language: two speech bubbles, one answering the other.
    language: { strokes: ['M4 6h13a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2h-6l-4 3.5V17H4a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2z', 'M22 12h6a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2h-1v3.5L23 23h-5a2 2 0 0 1-2-2v-1'] },
    // Text size: a small and a large letter A.
    text: { strokes: ['M3 25l5-13l5 13', 'M4.6 21h6.8', 'M15 25l6.5-18L28 25', 'M17.2 19h8.6'] },
    // Speech speed: a gauge with the needle forward.
    speed: { strokes: ['M5 22a11 11 0 1 1 22 0', 'M16 22l6-7'], dots: [[16, 22, 2.2]] },
    // Haptics: a phone shaking.
    vibrate: { strokes: ['M12 6h8a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2h-8a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2z', 'M5 11v10', 'M27 11v10', 'M2 14v4', 'M30 14v4'] },
    // Speak aloud: a speaker with sound.
    speaker: { strokes: ['M4 12h5l7-6v20l-7-6H4z', 'M21 11.5a6 6 0 0 1 0 9', 'M24.5 8a11 11 0 0 1 0 16'] },
    // Security: a padlock whose keyhole is a dot, for the PIN rules.
    lock: { strokes: ['M8 14h16a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2V16a2 2 0 0 1 2-2z', 'M10.5 14V10a5.5 5.5 0 0 1 11 0v4'], dots: [[16, 21, 2.2]] },
    // Bank App Auditor: a phone under a magnifier.
    auditor: { strokes: ['M5 4h11a2 2 0 0 1 2 2v20a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z', 'M22 12.5a4.5 4.5 0 1 0 0 9a4.5 4.5 0 1 0 0-9z', 'M25.3 20.3L29.5 24.5'] },
    chevron: { strokes: ['M12 6l10 10l-10 10'] },
    // Account: a wallet with the naira sign on its clasp.
    wallet: { strokes: ['M5 9h20a3 3 0 0 1 3 3v12a3 3 0 0 1-3 3H5a3 3 0 0 1-3-3V8a3 3 0 0 1 3-3h16v4', 'M21 15h7v6h-7a3 3 0 0 1 0-6z'], dots: [[22.5, 18, 1.4]] },
    plus: { strokes: ['M16 6v20', 'M6 16h20'] },
    // Saved contacts: an address card.
    contacts: { strokes: ['M5 5h20a2 2 0 0 1 2 2v18a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2z', 'M12 11a3 3 0 1 0 0 6a3 3 0 1 0 0-6z', 'M7 23c.8-2.7 2.8-4 5-4s4.2 1.3 5 4', 'M20 12h4', 'M20 17h4'] },
    // Hide amount: an eye with a slash.
    hide: { strokes: ['M2 16c3-6 8-9.5 14-9.5S27 10 30 16c-3 6-8 9.5-14 9.5S5 22 2 16z', 'M16 11a5 5 0 1 0 0 10a5 5 0 1 0 0-10z', 'M5 27L27 5'] },
    // Help: a question mark in a circle.
    help: { strokes: ['M16 3.5a12.5 12.5 0 1 0 0 25a12.5 12.5 0 1 0 0-25z', 'M12.2 12.5a3.9 3.9 0 0 1 7.6 1.2c0 2.6-3.8 3.2-3.8 5.8'], dots: [[16, 22.8, 1.7]] },
    person: { strokes: ['M16 4.5a5.5 5.5 0 1 0 0 11a5.5 5.5 0 1 0 0-11z', 'M5.5 28c0-6 4.7-10 10.5-10s10.5 4 10.5 10'] }
  };
</script>

<script lang="ts">
  let {
    name,
    size = 32,
    label,
    class: klass = ''
  }: { name: IconName; size?: number; label?: string; class?: string } = $props();
  const shape = $derived(SHAPES[name]);
</script>

<svg
  width={size}
  height={size}
  viewBox="0 0 32 32"
  fill="none"
  stroke="currentColor"
  stroke-width="2.75"
  stroke-linecap="round"
  stroke-linejoin="round"
  class={klass}
  role={label ? 'img' : undefined}
  aria-label={label}
  aria-hidden={label ? undefined : 'true'}
  focusable="false"
>
  {#each shape.strokes ?? [] as d}<path {d} />{/each}
  {#each shape.fills ?? [] as d}<path {d} fill="currentColor" stroke="none" />{/each}
  {#each shape.dots ?? [] as [cx, cy, r]}<circle {cx} {cy} {r} fill="currentColor" stroke="none" />{/each}
</svg>
