import { describe, expect, it } from 'vitest';
import { formatNaira, nairaToWords } from './words';

describe('words', () => {
  it('matches the backend read back', () => {
    expect(nairaToWords(2500)).toBe('two thousand, five hundred');
    expect(nairaToWords(150_250)).toBe('one hundred and fifty thousand, two hundred and fifty');
    expect(nairaToWords(500)).toBe('five hundred');
  });
  it('formats naira', () => {
    expect(formatNaira(1_450_000)).toBe('₦14,500');
  });
});
