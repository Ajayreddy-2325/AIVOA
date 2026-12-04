import { createSlice, type PayloadAction } from '@reduxjs/toolkit';

export const STEPS = [
  { id: 'ingest', label: 'Ingest source' },
  { id: 'extract_facts', label: 'Extract facts' },
  { id: 'ground_and_gap', label: 'Check evidence' },
  { id: 'investigate', label: 'Investigate' },
  { id: 'capa', label: 'Propose CAPA' },
  { id: 'validate', label: 'Validate' },
] as const;

type StepState = 'waiting' | 'running' | 'complete' | 'failed';
type RunStatus = 'ready' | 'running' | 'completed' | 'failed' | 'connection_lost';

type AiRunState = {
  runId: string | null;
  status: RunStatus;
  steps: Record<string, StepState>;
  activeNode: string | null;
  statusMessage: string | null;
  lastError: string | null;
  warnings: Array<Record<string, any>>;
  messages: string[];
  seenSeq: number;
  resumeToken: number;
  demoReplay: boolean;
};

const waitingSteps = () => Object.fromEntries(STEPS.map((step) => [step.id, 'waiting'])) as Record<string, StepState>;
const initialState: AiRunState = {
  runId: null, status: 'ready', steps: waitingSteps(), activeNode: null, statusMessage: null,
  lastError: null, warnings: [], messages: [], seenSeq: 0, resumeToken: 0, demoReplay: false,
};

const aiRunSlice = createSlice({
  name: 'aiRun',
  initialState,
  reducers: {
    beginRun(state, action: PayloadAction<string>) {
      state.runId = action.payload;
      state.status = 'running';
      state.steps = waitingSteps();
      state.activeNode = null;
      state.statusMessage = null;
      state.lastError = null;
      state.warnings = [];
      state.messages = [];
      state.seenSeq = 0;
      state.demoReplay = false;
    },
    receiveEvent(state, action: PayloadAction<{ event: string; data: Record<string, any> }>) {
      const { event, data } = action.payload;
      if (typeof data.seq === 'number' && data.seq <= state.seenSeq) return;
      if (typeof data.seq === 'number') state.seenSeq = data.seq;
      if (event === 'run_started') { state.status = 'running'; state.demoReplay = data.demo_replay === true; }
      if (event === 'node_start') {
        if (state.activeNode && state.steps[state.activeNode] === 'running') state.steps[state.activeNode] = 'complete';
        state.activeNode = data.node;
        state.steps[data.node] = 'running';
        state.statusMessage = null;
      }
      if (event === 'node_status') state.statusMessage = data.message;
      if (event === 'warning') state.warnings.push(data);
      if (event === 'run_complete') {
        state.status = 'completed';
        state.activeNode = null;
        state.steps = Object.fromEntries(STEPS.map((step) => [step.id, 'complete'])) as Record<string, StepState>;
        state.messages.push(`${data.evidence_count} evidence items · ${data.cause_count} hypotheses · ${data.gap_count} gaps · ${data.capa_count} CAPA proposals`);
      }
      if (event === 'run_error') {
        state.status = 'failed';
        state.lastError = data.message ?? 'The analysis could not be completed.';
        if (state.activeNode) state.steps[state.activeNode] = 'failed';
      }
    },
    connectionLost(state) {
      if (state.status === 'running') state.status = 'connection_lost';
    },
    resumeStream(state) {
      if (state.runId) {
        state.status = 'running';
        state.resumeToken += 1;
      }
    },
    clearRun() { return initialState; },
  },
});

export const { beginRun, receiveEvent, connectionLost, resumeStream, clearRun } = aiRunSlice.actions;
export default aiRunSlice.reducer;
