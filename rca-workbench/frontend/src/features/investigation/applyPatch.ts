import type { Analysis, PatchPayload, Provenance } from './model';

type PatchState = {
  analysis: Analysis;
  scalarProvenance: Record<string, Provenance>;
  tombstones: string[];
};

const isObject = (value: unknown): value is Record<string, any> =>
  Boolean(value) && typeof value === 'object' && !Array.isArray(value);

const hasId = (value: unknown): value is Record<string, any> =>
  isObject(value) && typeof value.id === 'string';

function mergeItem(existing: Record<string, any>, incoming: Record<string, any>): Record<string, any> {
  if (existing.origin === 'human' || existing.origin === 'ai_edited') return existing;
  return { ...existing, ...incoming, origin: 'ai', ai_value: incoming.ai_value ?? incoming };
}

function mergeArray(
  existing: unknown[], incoming: unknown[], mode: PatchPayload['mode'], tombstones: Set<string>,
): unknown[] {
  const byId = new Map(existing.filter(hasId).map((item) => [item.id, item]));
  const incomingIds = new Set<string>();
  const next = incoming.filter(hasId).flatMap((item) => {
    if (tombstones.has(item.id)) return [];
    incomingIds.add(item.id);
    const previous = byId.get(item.id);
    return [previous ? mergeItem(previous, item) : item];
  });
  const retained = existing.filter((item) => {
    if (!hasId(item) || incomingIds.has(item.id)) return false;
    if (item.origin === 'human' || item.origin === 'ai_edited') return true;
    return mode === 'merge';
  });
  if (!incoming.some(hasId) && !existing.some(hasId)) return incoming;
  return [...next, ...retained];
}

function mergeValue(
  current: unknown,
  incoming: unknown,
  path: string,
  mode: PatchPayload['mode'],
  state: PatchState,
): unknown {
  if (Array.isArray(incoming)) {
    const previousArray = Array.isArray(current) ? current : [];
    const itemCollection = incoming.some(hasId) || previousArray.some(hasId);
    const provenance = state.scalarProvenance[path];
    if (!itemCollection && (provenance?.origin === 'human' || provenance?.origin === 'ai_edited')) return current;
    return mergeArray(previousArray, incoming, mode, new Set(state.tombstones));
  }
  if (isObject(incoming)) {
    const previous = isObject(current) ? current : {};
    const merged: Record<string, unknown> = { ...previous };
    for (const [key, value] of Object.entries(incoming)) {
      const childPath = path ? `${path}.${key}` : key;
      merged[key] = mergeValue(previous[key], value, childPath, mode, state);
    }
    return merged;
  }
  const provenance = state.scalarProvenance[path];
  if (provenance?.origin === 'human' || provenance?.origin === 'ai_edited') return current;
  return incoming;
}

function recordAiProvenance(
  value: unknown,
  path: string,
  state: PatchState,
  sourceSpans: Record<string, Provenance>,
): void {
  if (path === 'classification.final' || path === 'warnings' || path.endsWith('.id') || value == null) return;
  if (Array.isArray(value)) {
    if (value.length === 0) return;
    if (!value.some(hasId)) {
      const existing = state.scalarProvenance[path];
      if (existing?.origin !== 'human' && existing?.origin !== 'ai_edited') {
        state.scalarProvenance[path] = { ...(sourceSpans[path] ?? {}), origin: 'ai', ai_value: value };
      }
      return;
    }
    value.filter(hasId).forEach((item) => recordAiProvenance(item, path, state, sourceSpans));
    return;
  }
  if (isObject(value)) {
    if (hasId(value)) return;
    Object.entries(value).forEach(([key, child]) => {
      recordAiProvenance(child, path ? `${path}.${key}` : key, state, sourceSpans);
    });
    return;
  }
  const existing = state.scalarProvenance[path];
  if (existing?.origin !== 'human' && existing?.origin !== 'ai_edited') {
    state.scalarProvenance[path] = { ...(sourceSpans[path] ?? {}), origin: 'ai', ai_value: value };
  }
}

export function applyPatch(state: PatchState, patch: PatchPayload): void {
  const previous = state.analysis;
  state.analysis = mergeValue(previous, patch.data, '', patch.mode, state) as Analysis;
  recordAiProvenance(patch.data, '', state, patch.source_spans ?? {});
}
