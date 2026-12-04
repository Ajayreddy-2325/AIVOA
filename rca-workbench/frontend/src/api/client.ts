import type { Analysis, Provenance } from '../features/investigation/model';

type ErrorBody = { error?: { code?: string; message?: string; blockers?: SubmitBlocker[] } };
export type Actor = { actorName: string; actorRole: 'Investigator' | 'QA Reviewer' };
export type SubmitBlocker = { path: string; message: string; item_id?: string };
export class ApiError extends Error {
  constructor(message: string, readonly code?: string, readonly blockers: SubmitBlocker[] = []) { super(message); }
}

async function request<T>(path: string, init?: RequestInit, actor?: Actor): Promise<T> {
  const headers = new Headers(init?.headers);
  if (actor) {
    headers.set('X-Actor-Name', actor.actorName);
    headers.set('X-Actor-Role', actor.actorRole);
  }
  const response = await fetch(path, { ...init, headers });
  if (!response.ok) {
    const body = await response.json().catch(() => ({})) as ErrorBody;
    throw new ApiError(body.error?.message ?? `Request failed (${response.status}).`, body.error?.code, body.error?.blockers ?? []);
  }
  return response.json() as Promise<T>;
}

export function startAnalysis(input: string | File, kind: 'text' | 'email' = 'text', actor?: Actor) {
  if (input instanceof File) {
    const form = new FormData();
    form.append('file', input);
    return request<{ run_id: string }>('/api/runs', { method: 'POST', body: form }, actor);
  }
  return request<{ run_id: string }>('/api/runs', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text: input, kind }),
  }, actor);
}

export async function fetchSample(filename: string, actor?: Actor): Promise<File> {
  const headers = new Headers();
  if (actor) { headers.set('X-Actor-Name', actor.actorName); headers.set('X-Actor-Role', actor.actorRole); }
  const response = await fetch(`/api/samples/${encodeURIComponent(filename)}`, { headers });
  if (!response.ok) throw new Error('Could not load the selected sample.');
  return new File([await response.blob()], filename, { type: response.headers.get('content-type') ?? '' });
}

export type SavedInvestigation = {
  id: string;
  rca_no: string;
  status: 'draft' | 'submitted';
  analysis: Analysis;
  scalar_provenance: Record<string, Provenance>;
  run_id: string | null;
};

export function getDocument(runId: string, actor?: Actor) {
  return request<{ text: string; filename: string | null }>(`/api/runs/${runId}/document`, undefined, actor);
}

export function saveInvestigation(payload: {
  analysis: Analysis;
  scalar_provenance: Record<string, Provenance>;
  run_id: string | null;
}, savedId: string | null, actor?: Actor) {
  return request<SavedInvestigation>(savedId ? `/api/investigations/${savedId}` : '/api/investigations', {
    method: savedId ? 'PUT' : 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  }, actor);
}

export function getInvestigation(id: string, actor?: Actor) {
  return request<SavedInvestigation>(`/api/investigations/${id}`, undefined, actor);
}

export type AuditEventView = {
  id: string; json_path: string | null; item_id: string | null; old_value: unknown; new_value: unknown;
  actor_name: string; actor_role: string; actor_type: 'ai' | 'human'; reason: string | null; ts: string | null;
};

export function getAudit(id: string, actor?: Actor) {
  return request<{ items: AuditEventView[] }>(`/api/investigations/${id}/audit`, undefined, actor);
}

export function submitInvestigation(id: string, actor: Actor) {
  return request<SavedInvestigation>(`/api/investigations/${id}/submit`, { method: 'POST' }, actor);
}

export function transitionCause(
  id: string, causeId: string, to: 'confirmed' | 'ruled_out', justification: string, actor: Actor,
) {
  return request<SavedInvestigation>(`/api/investigations/${id}/causes/${encodeURIComponent(causeId)}/transition`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ to, justification }),
  }, actor);
}

export type InvestigationSummary = {
  id: string; rca_no: string; status: 'draft' | 'submitted'; product: string | null; batch_no: string | null;
  equipment_id: string | null; deviation_type: string | null; updated_at: string | null;
};

export function listInvestigations(actor?: Actor) {
  return request<{ items: InvestigationSummary[] }>('/api/investigations', undefined, actor);
}

export type RefineChange = {
  target_id: string;
  label: string;
  field: string;
  old_value: string;
  new_value: string;
};

export function refineAnalysis(runId: string, requestText: string, analysis: Analysis, actor?: Actor) {
  return request<{ changes: RefineChange[]; note: string }>(`/api/runs/${encodeURIComponent(runId)}/refine`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ request: requestText, analysis }),
  }, actor);
}

export type RecurrenceMatch = {
  id: string;
  rca_no: string;
  product: string | null;
  batch_no: string | null;
  equipment_id: string | null;
  months_ago: number;
  matched_on: string;
  capa_summary: string;
};

export function getRecurrence(criteria: { equipmentId?: string | null; product?: string | null; deviationType?: string | null; excludeId?: string | null }, actor?: Actor) {
  const query = new URLSearchParams();
  if (criteria.equipmentId) query.set('equipment_id', criteria.equipmentId);
  if (criteria.product) query.set('product', criteria.product);
  if (criteria.deviationType) query.set('deviation_type', criteria.deviationType);
  if (criteria.excludeId) query.set('exclude_id', criteria.excludeId);
  return request<{ items: RecurrenceMatch[] }>(`/api/recurrence?${query.toString()}`, undefined, actor);
}
