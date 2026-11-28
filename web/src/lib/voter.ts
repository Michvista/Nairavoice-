// Port of FrameVoter.kt: speak only when three frames in a row agree, never
// repeat the same note until it leaves the frame, and say "not sure" rather
// than guess.
export type Frame = { label: string; confident: boolean };
export type Vote = { kind: 'note'; label: string } | { kind: 'unsure' } | { kind: 'wait' };

export class FrameVoter {
  private streakLabel: string | null = null;
  private streak = 0;
  private undecided = 0;
  private announced: string | null = null;
  private unsureSaid = false;

  constructor(
    private framesToAgree = 3,
    private unsureAfter = 8
  ) {}

  offer(frame: Frame): Vote {
    if (frame.label === 'NOT_A_NOTE') {
      this.reset();
      return { kind: 'wait' };
    }
    if (!frame.confident) {
      this.streak = 0;
      this.streakLabel = null;
      this.undecided += 1;
      if (this.undecided >= this.unsureAfter && !this.unsureSaid && this.announced === null) {
        this.unsureSaid = true;
        return { kind: 'unsure' };
      }
      return { kind: 'wait' };
    }
    if (frame.label === this.streakLabel) this.streak += 1;
    else {
      this.streakLabel = frame.label;
      this.streak = 1;
    }
    if (this.streak >= this.framesToAgree && this.announced !== frame.label) {
      this.announced = frame.label;
      this.undecided = 0;
      return { kind: 'note', label: frame.label };
    }
    return { kind: 'wait' };
  }

  reset() {
    this.streakLabel = null;
    this.streak = 0;
    this.undecided = 0;
    this.announced = null;
    this.unsureSaid = false;
  }
}
