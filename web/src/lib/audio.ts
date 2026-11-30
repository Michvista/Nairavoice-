// Turn a browser recording into the audio YarnGPT accepts best: 16 kHz mono
// WAV, at least two seconds long. YarnGPT refuses anything shorter (checked
// live), and a quick "What's my balance?" is often under two seconds, so the
// end is padded with silence. Converting also evens out the formats that
// different browsers record in (WebM on Chrome, MP4 on Safari).

const RATE = 16_000;
export const MIN_SECONDS = 2.3;

export function encodeWav(samples: Float32Array, rate = RATE): Blob {
  const buffer = new ArrayBuffer(44 + samples.length * 2);
  const view = new DataView(buffer);
  const text = (offset: number, value: string) => [...value].forEach((c, i) => view.setUint8(offset + i, c.charCodeAt(0)));
  text(0, 'RIFF');
  view.setUint32(4, 36 + samples.length * 2, true);
  text(8, 'WAVE');
  text(12, 'fmt ');
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true); // PCM
  view.setUint16(22, 1, true); // mono
  view.setUint32(24, rate, true);
  view.setUint32(28, rate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  text(36, 'data');
  view.setUint32(40, samples.length * 2, true);
  samples.forEach((s, i) => view.setInt16(44 + i * 2, Math.max(-1, Math.min(1, s)) * 0x7fff, true));
  return new Blob([buffer], { type: 'audio/wav' });
}

/** Pad to at least two seconds, as 16 kHz mono WAV. Returns the original if decoding fails. */
export async function toPaddedWav(recording: Blob): Promise<Blob> {
  try {
    const Context = window.AudioContext ?? (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    const decoder = new Context();
    const decoded = await decoder.decodeAudioData(await recording.arrayBuffer());
    decoder.close();
    const length = Math.ceil(Math.max(decoded.duration, MIN_SECONDS) * RATE);
    const offline = new OfflineAudioContext(1, length, RATE);
    const source = offline.createBufferSource();
    source.buffer = decoded;
    source.connect(offline.destination);
    source.start();
    const rendered = await offline.startRendering();
    return encodeWav(rendered.getChannelData(0));
  } catch {
    return recording;
  }
}
