import { describe, expect, it } from 'vitest';
import { applyPatch } from '../src/features/investigation/applyPatch.ts';

describe('applyPatch', () => {
  it('merges arrays by id and preserves human, edited, and tombstoned items', () => {
    const state = {
      analysis: {
        source_deviation: { product: 'Zorvantine HCl' },
        causes: [
          { id: 'c1', origin: 'ai', statement: 'Old AI wording', ai_value: { statement: 'Old AI wording' } },
          { id: 'c2', origin: 'ai_edited', statement: 'Investigator wording', ai_value: { statement: 'Original AI wording' } },
          { id: 'h1', origin: 'human', statement: 'Human cause' },
          { id: 'removed-before', origin: 'ai', statement: 'Deleted cause' },
        ],
      },
      scalarProvenance: {},
      tombstones: ['t1'],
    };

    applyPatch(state, {
      section: 'causes', mode: 'replace', source_spans: {},
      data: { causes: [
        { id: 'c1', origin: 'ai', statement: 'Updated AI wording', ai_value: { statement: 'Updated AI wording' } },
        { id: 'c3', origin: 'ai', statement: 'New AI cause' },
        { id: 't1', origin: 'ai', statement: 'Do not resurrect' },
      ] },
    });

    expect(state.analysis.source_deviation.product).toBe('Zorvantine HCl');
    expect(state.analysis.causes).toEqual([
      { id: 'c1', origin: 'ai', statement: 'Updated AI wording', ai_value: { statement: 'Updated AI wording' } },
      { id: 'c3', origin: 'ai', statement: 'New AI cause' },
      { id: 'c2', origin: 'ai_edited', statement: 'Investigator wording', ai_value: { statement: 'Original AI wording' } },
      { id: 'h1', origin: 'human', statement: 'Human cause' },
    ]);
  });

  it('does not overwrite a human-edited scalar and retains its original AI value', () => {
    const state = {
      analysis: { source_deviation: { product: 'Investigator correction' } },
      scalarProvenance: { 'source_deviation.product': { origin: 'ai_edited' as const, ai_value: 'Model value' } },
      tombstones: [],
    };

    applyPatch(state, {
      section: 'overview', mode: 'replace', source_spans: {},
      data: { source_deviation: { product: 'New model value', batch_no: 'B-12' } },
    });

    expect(state.analysis.source_deviation.product).toBe('Investigator correction');
    expect(state.scalarProvenance['source_deviation.product'].ai_value).toBe('Model value');
    expect(state.analysis.source_deviation.batch_no).toBe('B-12');
    expect(state.scalarProvenance['source_deviation.batch_no'].origin).toBe('ai');
  });

  it('preserves a human edit to a scalar array such as immediate actions', () => {
    const state = {
      analysis: { source_deviation: { immediate_actions: ['Operator isolated the batch'] } },
      scalarProvenance: { 'source_deviation.immediate_actions': { origin: 'ai_edited' as const, ai_value: ['QA placed the batch on hold'] } },
      tombstones: [],
    };

    applyPatch(state, {
      section: 'overview', mode: 'replace', source_spans: {},
      data: { source_deviation: { immediate_actions: ['Model replacement text'] } },
    });

    expect(state.analysis.source_deviation.immediate_actions).toEqual(['Operator isolated the batch']);
  });
});
