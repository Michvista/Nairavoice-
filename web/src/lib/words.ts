// Amounts in words, matching the backend read back exactly.
const UNITS =
  'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split(' ');
const TENS = '_ _ twenty thirty forty fifty sixty seventy eighty ninety'.split(' ');
const SCALES: [number, string][] = [
  [1_000_000_000, 'billion'],
  [1_000_000, 'million'],
  [1_000, 'thousand']
];

function belowThousand(value: number): string {
  const parts: string[] = [];
  const hundreds = Math.floor(value / 100);
  const rest = value % 100;
  if (hundreds) parts.push(`${UNITS[hundreds]} hundred`);
  if (rest) {
    if (hundreds) parts.push('and');
    if (rest < 20) parts.push(UNITS[rest]);
    else parts.push(rest % 10 ? `${TENS[Math.floor(rest / 10)]} ${UNITS[rest % 10]}` : TENS[rest / 10]);
  }
  return parts.join(' ');
}

export function nairaToWords(value: number): string {
  if (value === 0) return 'zero';
  const chunks: string[] = [];
  let remaining = value;
  for (const [size, name] of SCALES) {
    const count = Math.floor(remaining / size);
    remaining %= size;
    if (count) chunks.push(`${belowThousand(count)} ${name}`);
  }
  if (remaining) chunks.push(belowThousand(remaining));
  return chunks.join(', ');
}

export function formatNaira(kobo: number): string {
  return '₦' + (kobo / 100).toLocaleString('en-NG', { maximumFractionDigits: 2 });
}
