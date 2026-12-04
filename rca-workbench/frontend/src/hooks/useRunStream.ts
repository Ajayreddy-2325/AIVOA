import { useEffect, useRef } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import type { AppDispatch, RootState } from '../app/store';
import { connectionLost, receiveEvent } from '../features/ai/aiRunSlice';
import { receivePatch } from '../features/investigation/investigationSlice';
import type { PatchPayload } from '../features/investigation/model';

const EVENT_NAMES = ['run_started', 'node_start', 'node_status', 'patch', 'warning', 'run_complete', 'run_error'];

export function useRunStream() {
  const dispatch = useDispatch<AppDispatch>();
  const runId = useSelector((state: RootState) => state.aiRun.runId);
  const resumeToken = useSelector((state: RootState) => state.aiRun.resumeToken);
  const lastSeq = useRef(0);
  const lastRunId = useRef<string | null>(null);

  useEffect(() => {
    if (!runId) return undefined;
    if (lastRunId.current !== runId) {
      lastRunId.current = runId;
      lastSeq.current = 0;
    }
    let errors = 0;
    const source = new EventSource(`/api/runs/${runId}/events?last_event_id=${lastSeq.current}`);
    source.onopen = () => { errors = 0; };
    const handlers = EVENT_NAMES.map((name) => {
      const handler = (event: Event) => {
        const data = JSON.parse((event as MessageEvent<string>).data) as Record<string, any>;
        if (typeof data.seq === 'number' && data.seq <= lastSeq.current) return;
        if (typeof data.seq === 'number') lastSeq.current = data.seq;
        dispatch(receiveEvent({ event: name, data }));
        if (name === 'patch') dispatch(receivePatch(data as PatchPayload));
        if (name === 'run_complete' || name === 'run_error') source.close();
      };
      source.addEventListener(name, handler);
      return [name, handler] as const;
    });
    source.onerror = () => {
      errors += 1;
      if (errors >= 3 && source.readyState !== EventSource.CLOSED) {
        source.close();
        dispatch(connectionLost());
      }
    };
    return () => {
      handlers.forEach(([name, handler]) => source.removeEventListener(name, handler));
      source.close();
    };
  }, [dispatch, runId, resumeToken]);
}
