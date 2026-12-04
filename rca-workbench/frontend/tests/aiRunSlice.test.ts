import { describe, expect, it } from 'vitest';
import reducer, { beginRun, receiveEvent } from '../src/features/ai/aiRunSlice';

describe('AI run states', () => {
  it('shows cache replay mode and marks the failed graph step', () => {
    let state = reducer(undefined, beginRun('run-1'));
    state = reducer(state, receiveEvent({ event: 'run_started', data: { run_id: 'run-1', demo_replay: true } }));
    state = reducer(state, receiveEvent({ event: 'node_start', data: { node: 'investigate' } }));
    state = reducer(state, receiveEvent({ event: 'run_error', data: { message: 'Exact cache entry missing.' } }));

    expect(state.demoReplay).toBe(true);
    expect(state.status).toBe('failed');
    expect(state.steps.investigate).toBe('failed');
    expect(state.lastError).toBe('Exact cache entry missing.');
  });

  it('clears replay mode for a new live run', () => {
    let state = reducer(undefined, beginRun('cached-run'));
    state = reducer(state, receiveEvent({ event: 'run_started', data: { demo_replay: true } }));
    state = reducer(state, beginRun('live-run'));
    expect(state.demoReplay).toBe(false);
  });
});
