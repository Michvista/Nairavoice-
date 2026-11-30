import { describe, expect, it } from 'vitest';
import { encodeWav } from './audio';

describe('encodeWav', () => {
  it('writes a 16 kHz mono PCM header and samples', async () => {
    const blob = encodeWav(new Float32Array(16_000 * 2));
    const view = new DataView(await blob.arrayBuffer());
    expect(blob.type).toBe('audio/wav');
    expect(view.getUint32(24, true)).toBe(16_000);
    expect(view.getUint16(22, true)).toBe(1);
    expect(blob.size).toBe(44 + 16_000 * 2 * 2);
  });
});
