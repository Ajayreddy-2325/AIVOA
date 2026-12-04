import { describe, expect, it } from 'vitest';
import reducer, { addWhyStep, applyChatRefinement, editItem, receivePatch } from '../src/features/investigation/investigationSlice';

const initial = () => reducer(undefined, { type: 'test/init' });

function withWhyStep() {
  return reducer(initial(), receivePatch({
    section: 'investigation', mode: 'replace', data: { why_chain: { cause_id: null, steps: [{
      id: 'ai_why', question: 'Why did the event occur?', answer: 'The system allowed it.', evidence_ids: [],
      mapped_6m: 'Method', is_systemic_last: true, origin: 'ai', ai_value: { question: 'Why did the event occur?', answer: 'The system allowed it.' },
    }] } },
  }));
}

describe('investigation editing', () => {
  it('inserts a human Why step below its stable ID and clears the former final marker', () => {
    const state = reducer(withWhyStep(), addWhyStep({ id: 'h_new_why', afterId: 'ai_why' }));
    expect(state.analysis.why_chain.steps.map((step: any) => step.id)).toEqual(['ai_why', 'h_new_why']);
    expect(state.analysis.why_chain.steps[0].is_systemic_last).toBe(false);
    expect(state.analysis.why_chain.steps[1].origin).toBe('human');
  });

  it('applies only proposal fields whose old values still match', () => {
    const state = reducer(withWhyStep(), applyChatRefinement([
      { target_id: 'ai_why', field: 'question', old_value: 'Why did the event occur?', new_value: 'Why did the control fail?' },
      { target_id: 'ai_why', field: 'answer', old_value: 'Changed while AI was thinking', new_value: 'Unsafe overwrite' },
    ]));
    expect(state.analysis.why_chain.steps[0].question).toBe('Why did the control fail?');
    expect(state.analysis.why_chain.steps[0].answer).toBe('The system allowed it.');
    expect(state.analysis.why_chain.steps[0].origin).toBe('ai_edited');
  });

  it('preserves a human edit when a later refinement targets the same item', () => {
    const edited = reducer(withWhyStep(), editItem({ id: 'ai_why', field: 'answer', value: 'My human answer' }));
    const state = reducer(edited, applyChatRefinement([
      { target_id: 'ai_why', field: 'answer', old_value: 'The system allowed it.', new_value: 'AI rewrite' },
    ]));
    expect(state.analysis.why_chain.steps[0].answer).toBe('My human answer');
  });
});
