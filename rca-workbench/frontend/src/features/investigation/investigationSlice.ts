import { createSlice, type PayloadAction } from '@reduxjs/toolkit';
import { applyPatch } from './applyPatch';
import { emptyAnalysis, type Analysis, type PatchPayload, type Provenance } from './model';

type InvestigationState = {
  analysis: Analysis;
  scalarProvenance: Record<string, Provenance>;
  tombstones: string[];
  dirty: boolean;
  lastPatched: string | null;
  runId: string | null;
  savedId: string | null;
  rcaNo: string | null;
  status: 'draft' | 'submitted';
  refineRequest: string;
};

const initialState: InvestigationState = {
  analysis: emptyAnalysis(), scalarProvenance: {}, tombstones: [], dirty: false,
  lastPatched: null, runId: null, savedId: null, rcaNo: null, status: 'draft', refineRequest: '',
};

function findItem(value: unknown, id: string, visit: (item: Record<string, any>) => void): boolean {
  if (Array.isArray(value)) return value.some((item) => findItem(item, id, visit));
  if (!value || typeof value !== 'object') return false;
  const object = value as Record<string, unknown>;
  if (object.id === id) {
    visit(object as Record<string, any>);
    return true;
  }
  return Object.values(object).some((child) => findItem(child, id, visit));
}

function setNested(target: Record<string, any>, path: string, value: unknown): void {
  const parts = path.split('.');
  const last = parts.pop();
  let cursor = target;
  parts.forEach((part) => {
    cursor[part] ??= {};
    cursor = cursor[part];
  });
  if (last) cursor[last] = value;
}

function getNested(target: Record<string, any>, path: string): unknown {
  return path.split('.').reduce<unknown>((value, part) => value && typeof value === 'object' ? (value as Record<string, unknown>)[part] : undefined, target);
}

type ChatChange = { target_id: string; field: string; old_value: string; new_value: string };

const investigationSlice = createSlice({
  name: 'investigation',
  initialState,
  reducers: {
    receivePatch(state, action: PayloadAction<PatchPayload>) {
      applyPatch(state, action.payload);
      state.lastPatched = action.payload.section;
      state.dirty = true;
    },
    editScalar(state, action: PayloadAction<{ path: string; value: unknown }>) {
      const { path, value } = action.payload;
      const parts = path.split('.');
      const last = parts.pop();
      let cursor = state.analysis;
      parts.forEach((part) => { cursor[part] ??= {}; cursor = cursor[part]; });
      if (!last) return;
      const oldValue = cursor[last];
      cursor[last] = value;
      const prior = state.scalarProvenance[path];
      state.scalarProvenance[path] = {
        origin: prior?.origin === 'human' ? 'human' : prior ? 'ai_edited' : 'human',
        ai_value: prior?.ai_value ?? oldValue,
        source_span: prior?.source_span,
        quote_status: prior?.quote_status,
        char_start: prior?.char_start,
        char_end: prior?.char_end,
        page: prior?.page,
      };
      state.dirty = true;
    },
    editItem(state, action: PayloadAction<{ id: string; field: string; value: unknown }>) {
      findItem(state.analysis, action.payload.id, (item) => {
        if (item.origin === 'ai') {
          item.ai_value ??= JSON.parse(JSON.stringify(item));
          item.origin = 'ai_edited';
        } else if (!item.origin) {
          item.origin = 'human';
        }
        setNested(item, action.payload.field, action.payload.value);
      });
      state.dirty = true;
    },
    editAnalysisField(state, action: PayloadAction<{ path: string; value: unknown }>) {
      setNested(state.analysis, action.payload.path, action.payload.value);
      state.dirty = true;
    },
    addWhyStep(state, action: PayloadAction<{ id: string; afterId?: string }>) {
      const steps = state.analysis.why_chain?.steps ?? (state.analysis.why_chain = { cause_id: null, steps: [] }).steps;
      const step = { id: action.payload.id, question: '', answer: '', evidence_ids: [], mapped_6m: null, is_systemic_last: false, origin: 'human' };
      const index = action.payload.afterId ? steps.findIndex((item: any) => item.id === action.payload.afterId) : -1;
      if (index >= 0 && index === steps.length - 1 && steps[index].is_systemic_last) {
        if (steps[index].origin === 'ai') {
          steps[index].ai_value ??= JSON.parse(JSON.stringify(steps[index]));
          steps[index].origin = 'ai_edited';
        }
        steps[index].is_systemic_last = false;
      }
      steps.splice(index < 0 ? steps.length : index + 1, 0, step);
      state.dirty = true;
    },
    addFishboneItem(state, action: PayloadAction<{ id: string; category: string }>) {
      state.analysis.fishbone ??= {};
      state.analysis.fishbone[action.payload.category] ??= [];
      state.analysis.fishbone[action.payload.category].push({ id: action.payload.id, text: '', evidence_ids: [], origin: 'human' });
      state.dirty = true;
    },
    addCapaItem(state, action: PayloadAction<{ id: string }>) {
      state.analysis.capa ??= [];
      state.analysis.capa.push({
        id: action.payload.id, type: 'corrective', description: '', rationale: '', cause_ids: [], owner: '', due_date: '',
        effectiveness: { metric: '', data_source: '', target: '', window: '', start_trigger: 'VOI complete', failure_action: 'Reopen CAPA' },
        status: 'open', origin: 'human',
      });
      state.dirty = true;
    },
    promoteWhyToCause(state, action: PayloadAction<{ causeId: string; stepId: string }>) {
      const step = state.analysis.why_chain?.steps?.find((item: any) => item.id === action.payload.stepId);
      if (!step?.answer?.trim()) return;
      state.analysis.causes ??= [];
      state.analysis.causes.push({
        id: action.payload.causeId, statement: step.answer, category: 'root', mapped_6m: step.mapped_6m ?? 'Method',
        human_factor_type: null, evidence_links: (step.evidence_ids ?? []).map((evidence_id: string) => ({ evidence_id, stance: 'supports' })),
        systemic_links: [], investigator_disposition: null, to_confirm: [], status: 'hypothesis',
        confidence: { level: 'low', reasons: ['Promoted from a Why step; review evidence before disposition.'] }, review: null, origin: 'human',
      });
      const oldCauseId = state.analysis.why_chain.cause_id;
      state.analysis.why_chain.cause_id = action.payload.causeId;
      state.scalarProvenance['why_chain.cause_id'] = { origin: 'human', ai_value: oldCauseId };
      state.dirty = true;
    },
    promoteFishboneToCause(state, action: PayloadAction<{ causeId: string; itemId: string; category: string }>) {
      const items = state.analysis.fishbone?.[action.payload.category] ?? [];
      const item = items.find((entry: any) => entry.id === action.payload.itemId);
      if (!item?.text?.trim()) return;
      state.analysis.causes ??= [];
      state.analysis.causes.push({
        id: action.payload.causeId, statement: item.text, category: 'contributing', mapped_6m: action.payload.category,
        human_factor_type: null, evidence_links: (item.evidence_ids ?? []).map((evidence_id: string) => ({ evidence_id, stance: 'supports' })),
        systemic_links: [], investigator_disposition: null, to_confirm: [], status: 'hypothesis',
        confidence: { level: 'low', reasons: ['Promoted from a fishbone factor; review evidence before disposition.'] }, review: null, origin: 'human',
      });
      state.dirty = true;
    },
    applyChatRefinement(state, action: PayloadAction<ChatChange[]>) {
      const grouped = new Map<string, ChatChange[]>();
      action.payload.forEach((change) => grouped.set(change.target_id, [...(grouped.get(change.target_id) ?? []), change]));
      grouped.forEach((changes, id) => {
        const locations = [
          { section: 'investigation', path: 'why_chain.steps', items: state.analysis.why_chain?.steps ?? [] },
          ...Object.entries(state.analysis.fishbone ?? {}).map(([category, items]: [string, any]) => ({ section: 'investigation', path: `fishbone.${category}`, items })),
          { section: 'capa', path: 'capa', items: state.analysis.capa ?? [] },
        ];
        const location = locations.find((candidate) => candidate.items.some((item: any) => item.id === id));
        const item = location?.items.find((entry: any) => entry.id === id);
        if (!item || item.origin !== 'ai') return;
        const applicable = changes.filter((change) => getNested(item, change.field) === change.old_value);
        if (!applicable.length || !location) return;
        const updated = JSON.parse(JSON.stringify(item));
        applicable.forEach((change) => setNested(updated, change.field, change.new_value));
        const patchData: Record<string, any> = {};
        setNested(patchData, location.path, [updated]);
        applyPatch(state, { section: location.section, mode: 'merge', data: patchData, source_spans: {} });
        findItem(state.analysis, id, (patched) => { patched.origin = 'ai_edited'; });
      });
      state.dirty = true;
    },
    restoreSnapshot(state, action: PayloadAction<{ analysis: Analysis; scalarProvenance: Record<string, Provenance>; dirty: boolean }>) {
      state.analysis = action.payload.analysis;
      state.scalarProvenance = action.payload.scalarProvenance;
      state.dirty = action.payload.dirty;
    },
    setRefineRequest(state, action: PayloadAction<string>) { state.refineRequest = action.payload; },
    deleteItem(state, action: PayloadAction<string>) {
      state.tombstones.push(action.payload);
      const prune = (value: unknown): unknown => {
        if (Array.isArray(value)) return value.filter((item) => !(item && typeof item === 'object' && (item as Record<string, unknown>).id === action.payload)).map(prune);
        if (!value || typeof value !== 'object') return value;
        return Object.fromEntries(Object.entries(value as Record<string, unknown>).map(([key, child]) => [key, prune(child)]));
      };
      state.analysis = prune(state.analysis) as Analysis;
      state.dirty = true;
    },
    setRunId(state, action: PayloadAction<string>) { state.runId = action.payload; },
    loadSaved(state, action: PayloadAction<{ id: string; rca_no: string; status: 'draft' | 'submitted'; run_id: string | null; analysis: Analysis; scalar_provenance: Record<string, Provenance> }>) {
      state.analysis = action.payload.analysis;
      state.scalarProvenance = action.payload.scalar_provenance ?? {};
      state.savedId = action.payload.id;
      state.rcaNo = action.payload.rca_no;
      state.status = action.payload.status;
      state.runId = action.payload.run_id;
      state.dirty = false;
      state.lastPatched = null;
    },
    resetInvestigation() { return initialState; },
    savedDraft(state) { state.dirty = false; },
  },
});

export const { receivePatch, editScalar, editItem, editAnalysisField, addWhyStep, addFishboneItem, addCapaItem, promoteWhyToCause, promoteFishboneToCause, applyChatRefinement, restoreSnapshot, setRefineRequest, deleteItem, setRunId, loadSaved, resetInvestigation, savedDraft } = investigationSlice.actions;
export default investigationSlice.reducer;
