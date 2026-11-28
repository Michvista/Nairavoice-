import { describe, expect, it } from 'vitest';
import { SHAPES } from './icons/Icon.svelte';
import { GUIDES } from './guides';

describe('guides', () => {
  it('give every page short, complete steps with real icons', () => {
    for (const [page, guide] of Object.entries(GUIDES)) {
      expect(guide.steps.length, page).toBeGreaterThanOrEqual(3);
      for (const step of guide.steps) {
        expect(SHAPES[step.icon], `${page}: ${step.icon}`).toBeDefined();
        expect(step.title.length).toBeGreaterThan(3);
        expect(step.body.split(' ').length, step.title).toBeLessThanOrEqual(45);
      }
    }
  });
});
