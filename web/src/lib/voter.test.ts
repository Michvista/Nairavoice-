import { describe, expect, it } from 'vitest';
import { FrameVoter } from './voter';

const note = (label: string, confident = true) => ({ label, confident });

describe('FrameVoter', () => {
  it('speaks after three agreeing frames, once', () => {
    const voter = new FrameVoter();
    expect(voter.offer(note('N500')).kind).toBe('wait');
    expect(voter.offer(note('N500')).kind).toBe('wait');
    expect(voter.offer(note('N500'))).toEqual({ kind: 'note', label: 'N500' });
    expect(voter.offer(note('N500')).kind).toBe('wait');
  });

  it('never speaks a value from unsure frames', () => {
    const voter = new FrameVoter(3, 4);
    const votes = [1, 2, 3, 4].map(() => voter.offer(note('N1000', false)).kind);
    expect(votes).toEqual(['wait', 'wait', 'wait', 'unsure']);
  });

  it('speaks the same value again after the note leaves the frame', () => {
    const voter = new FrameVoter();
    [1, 2, 3].forEach(() => voter.offer(note('N100')));
    voter.offer(note('NOT_A_NOTE'));
    [1, 2].forEach(() => voter.offer(note('N100')));
    expect(voter.offer(note('N100')).kind).toBe('note');
  });
});
