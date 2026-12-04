import { useEffect, useRef, useState } from 'react';
import { Button, Checkbox, Text, Textarea } from '@mantine/core';
import { useDispatch, useSelector } from 'react-redux';
import type { AppDispatch, RootState } from '../../app/store';
import { refineAnalysis, type RefineChange } from '../../api/client';
import { applyChatRefinement, restoreSnapshot, setRefineRequest } from '../investigation/investigationSlice';

type UndoSnapshot = { analysis: any; scalarProvenance: Record<string, any>; dirty: boolean };

function getItemById(value: any, id: string): any {
  if (Array.isArray(value)) {
    for (const item of value) { const found = getItemById(item, id); if (found) return found; }
  } else if (value && typeof value === 'object') {
    if (value.id === id) return value;
    for (const child of Object.values(value)) { const found = getItemById(child, id); if (found) return found; }
  }
  return null;
}

function fieldValue(item: any, path: string): unknown {
  return path.split('.').reduce((value, part) => value && typeof value === 'object' ? value[part] : undefined, item);
}

function fieldLabel(field: string): string {
  const labels: Record<string, string> = {
    question: 'Question', answer: 'Answer', text: 'Factor', description: 'Action description', rationale: 'Rationale',
    'effectiveness.metric': 'Effectiveness metric', 'effectiveness.data_source': 'Effectiveness data source',
    'effectiveness.target': 'Effectiveness target', 'effectiveness.window': 'Effectiveness window',
    'effectiveness.start_trigger': 'Start trigger', 'effectiveness.failure_action': 'Failure action',
  };
  return labels[field] ?? field;
}

export function RefinementPanel() {
  const dispatch = useDispatch<AppDispatch>();
  const investigation = useSelector((state: RootState) => state.investigation);
  const runStatus = useSelector((state: RootState) => state.aiRun.status);
  const demoReplay = useSelector((state: RootState) => state.aiRun.demoReplay);
  const actor = useSelector((state: RootState) => ({ actorName: state.session.actorName, actorRole: state.session.actorRole }));
  const [requestText, setRequestText] = useState('');
  const [changes, setChanges] = useState<RefineChange[]>([]);
  const [selected, setSelected] = useState<Record<string, boolean>>({});
  const [note, setNote] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [outcomes, setOutcomes] = useState<string[]>([]);
  const [undo, setUndo] = useState<UndoSnapshot | null>(null);
  const requestRef = useRef<HTMLTextAreaElement>(null);
  const undoTimer = useRef<number | null>(null);

  useEffect(() => {
    if (!investigation.refineRequest) return;
    setRequestText(investigation.refineRequest);
    dispatch(setRefineRequest(''));
    window.setTimeout(() => requestRef.current?.focus(), 0);
  }, [investigation.refineRequest, dispatch]);

  useEffect(() => () => { if (undoTimer.current !== null) window.clearTimeout(undoTimer.current); }, []);

  if (!investigation.runId) return null;

  const canRefine = !demoReplay && investigation.status !== 'submitted' && (runStatus === 'completed' || Boolean(investigation.savedId));

  const ask = async () => {
    if (!investigation.runId || !requestText.trim()) return;
    setBusy(true); setError(null); setChanges([]); setOutcomes([]); setNote('');
    try {
      const result = await refineAnalysis(investigation.runId, requestText.trim(), investigation.analysis, actor);
      setChanges(result.changes);
      setSelected(Object.fromEntries(result.changes.map((change) => [`${change.target_id}:${change.field}`, true])));
      setNote(result.note);
      if (!result.changes.length && !result.note) setNote('No safe refinement was suggested.');
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not create a refinement proposal.');
    } finally { setBusy(false); }
  };

  const apply = () => {
    const selectedChanges = changes.filter((change) => selected[`${change.target_id}:${change.field}`]);
    if (!selectedChanges.length) return;
    const applicable: RefineChange[] = [];
    const skipped: string[] = [];
    selectedChanges.forEach((change) => {
      const item = getItemById(investigation.analysis, change.target_id);
      if (item?.origin === 'ai' && fieldValue(item, change.field) === change.old_value) applicable.push(change);
      else {
        skipped.push(`Field changed — skipped: ${change.label} · ${fieldLabel(change.field)}.`);
        if (item?.origin === 'human' || item?.origin === 'ai_edited') skipped.push(`Kept your edit: ${change.label} · ${fieldLabel(change.field)}.`);
      }
    });
    if (applicable.length) {
      if (undoTimer.current !== null) window.clearTimeout(undoTimer.current);
      const snapshot: UndoSnapshot = {
        analysis: JSON.parse(JSON.stringify(investigation.analysis)),
        scalarProvenance: JSON.parse(JSON.stringify(investigation.scalarProvenance)),
        dirty: investigation.dirty,
      };
      dispatch(applyChatRefinement(applicable));
      setUndo(snapshot);
      undoTimer.current = window.setTimeout(() => setUndo(null), 10_000);
      skipped.unshift(`Applied ${applicable.length} suggested change${applicable.length === 1 ? '' : 's'}.`);
    }
    setOutcomes(skipped);
    setChanges([]);
  };

  const undoChanges = () => {
    if (!undo) return;
    dispatch(restoreSnapshot(undo));
    setUndo(null);
    if (undoTimer.current !== null) window.clearTimeout(undoTimer.current);
    setOutcomes(['AI refinement undone.']);
  };

  return <section className="refine-panel" aria-label="Refine with AI">
    <div className="refine-heading"><div><span className="eyebrow">CHAT REFINEMENT</span><Text size="sm" fw={650} mt={3}>Ask for a focused change</Text></div><Text size="xs" c="dimmed">Review each field before applying</Text></div>
    <Textarea
      ref={requestRef}
      id="refine-request"
      label="Refinement request"
      value={requestText}
      maxLength={1000}
      minRows={3}
      maxRows={6}
      placeholder="Make CAPA 2 more specific, or focus the 5 Whys on the chilled-water utility…"
      onChange={(event) => setRequestText(event.currentTarget.value)}
      disabled={busy || !canRefine}
    />
    <div className="refine-actions"><Text size="xs" c="dimmed">Suggestions keep stable item IDs and never change a human edit.</Text><Button size="xs" onClick={() => void ask()} disabled={busy || !requestText.trim() || !canRefine} loading={busy}>Ask AI</Button></div>
    {demoReplay && investigation.status !== 'submitted' && <Text size="xs" c="dimmed">Chat refinement is disabled in cache-only replay because no matching chat request is cached.</Text>}
    {!canRefine && !demoReplay && investigation.status !== 'submitted' && <Text size="xs" c="dimmed">Chat refinement becomes available when this analysis run finishes.</Text>}
    {error && <div className="inline-error" role="alert">{error}</div>}
    {note && <div className="refine-note" role="status">{note}</div>}
    {changes.length > 0 && <div className="diff-card" aria-label="Suggested changes">
      <div className="diff-card-heading"><div><span className="eyebrow">PROPOSED DIFF</span><Text size="sm" fw={650}>Choose changes to apply</Text></div><BadgeCount count={changes.length} /></div>
      {changes.map((change) => {
        const key = `${change.target_id}:${change.field}`;
        return <label className="diff-change" key={key}>
          <Checkbox aria-label={`Apply ${change.label} ${fieldLabel(change.field)} change`} checked={Boolean(selected[key])} onChange={(event) => setSelected((value) => ({ ...value, [key]: event.currentTarget.checked }))} />
          <span className="diff-change-body"><b>{change.label} · {fieldLabel(change.field)}</b><del>{change.old_value}</del><strong>{change.new_value}</strong></span>
        </label>;
      })}
      <div className="diff-footer"><Button size="xs" variant="default" onClick={() => { setChanges([]); setNote('Proposal discarded.'); }}>Discard</Button><Button size="xs" onClick={apply} disabled={!changes.some((change) => selected[`${change.target_id}:${change.field}`])}>Apply selected</Button></div>
    </div>}
    {outcomes.length > 0 && <div className="refine-outcomes" role="status">{outcomes.map((outcome, index) => <span key={`${outcome}-${index}`}>{outcome}</span>)}</div>}
    {undo && <div className="undo-toast" role="status"><span>Refinement applied · Undo available for 10 seconds</span><Button size="xs" variant="white" onClick={undoChanges}>Undo</Button></div>}
  </section>;
}

function BadgeCount({ count }: { count: number }) {
  return <span className="diff-count">{count} field{count === 1 ? '' : 's'}</span>;
}
