import { useState } from 'react';
import { Badge, Button, Checkbox, Modal, Select, Text, Textarea } from '@mantine/core';
import { useDispatch, useSelector } from 'react-redux';
import type { AppDispatch, RootState } from '../../app/store';
import type { ActorRole } from '../session/sessionSlice';
import { editAnalysisField, editItem } from './investigationSlice';
import { AIField, ItemProvenance } from '../../components/AIField';

type TransitionTarget = { causeId: string; to: 'confirmed' | 'ruled_out' } | null;

export function CausesSection({
  locked, status, actorRole, onTransition,
}: {
  locked: boolean;
  status: 'draft' | 'submitted';
  actorRole: ActorRole;
  onTransition: (causeId: string, to: 'confirmed' | 'ruled_out', justification: string) => Promise<void>;
}) {
  const dispatch = useDispatch<AppDispatch>();
  const { analysis } = useSelector((state: RootState) => state.investigation);
  const [dismissCauseId, setDismissCauseId] = useState<string | null>(null);
  const [dismissReason, setDismissReason] = useState('');
  const [transitionTarget, setTransitionTarget] = useState<TransitionTarget>(null);
  const [transitionReason, setTransitionReason] = useState('');
  const [actionError, setActionError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const causes = analysis.causes ?? [];
  const gaps = analysis.gaps ?? [];
  const readOnly = locked || status === 'submitted';
  const evidenceById = new Map((analysis.evidence ?? []).map((item: any) => [item.id, item]));

  const setDisposition = (causeId: string, value: 'pursue' | 'dismissed', reason: string | null) => {
    dispatch(editItem({ id: causeId, field: 'investigator_disposition', value: { value, reason } }));
  };

  const saveTransition = async () => {
    if (!transitionTarget || !transitionReason.trim()) return;
    setSaving(true); setActionError(null);
    try {
      await onTransition(transitionTarget.causeId, transitionTarget.to, transitionReason.trim());
      setTransitionTarget(null); setTransitionReason('');
    } catch (error) {
      setActionError(error instanceof Error ? error.message : 'QA disposition failed.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="section-stack">
      <div className="section-intro"><p>Cause status and confidence are computed from located primary records. Only QA can confirm or rule out a cause.</p><span>{causes.length} cause hypotheses</span></div>
      {status === 'submitted' && <div className="governance-note"><b>Submitted for QA review</b><span>The Investigator disposition is locked. QA Reviewer actions are recorded in the audit history.</span></div>}
      {causes.length === 0 && <div className="empty-inline">Root-cause and contributing-factor suggestions will appear here.</div>}
      <div className="cause-list">
        {causes.map((cause: any) => {
          const disposition = typeof cause.investigator_disposition === 'string'
            ? { value: cause.investigator_disposition, reason: cause.disposition_reason }
            : cause.investigator_disposition ?? {};
          const hasPrimarySupport = (cause.evidence_links ?? []).some((link: any) => {
            const evidence: any = evidenceById.get(link.evidence_id);
            return link.stance === 'supports' && evidence?.nature === 'primary_record' && ['verified', 'fuzzy'].includes(evidence?.quote_status);
          });
          const reviewed = ['confirmed', 'ruled_out'].includes(cause.status);
          return <article className="cause-card" id={`cause-${cause.id}`} key={cause.id}>
            <div className="cause-heading">
              <div><span className="eyebrow">{cause.category === 'root' ? 'ROOT CAUSE' : 'CONTRIBUTING FACTOR'}</span><h3>{cause.category === 'root' ? 'Root cause hypothesis' : 'Contributing hypothesis'}</h3></div>
              <div className="cause-badges"><Badge color={cause.status === 'evidence_indicated' || cause.status === 'confirmed' ? 'teal' : cause.status === 'ruled_out' ? 'gray' : 'yellow'} variant="light">{String(cause.status ?? 'hypothesis').replaceAll('_', ' ')}</Badge><Badge variant="outline">{cause.confidence?.level ?? 'low'} confidence</Badge></div>
            </div>
            <div className="item-title-row"><ItemProvenance item={cause} />{cause.mapped_6m && <Badge size="xs" variant="outline">{cause.mapped_6m}</Badge>}</div>
            <AIField label="Cause statement" value={cause.statement} provenance={cause} aiValue={cause.ai_value?.statement} multiline disabled={readOnly} onChange={(value) => dispatch(editItem({ id: cause.id, field: 'statement', value }))} />
            {cause.evidence_links?.length > 0 && <div className="linked-evidence"><b>Evidence links</b>{cause.evidence_links.map((link: any) => {
              const evidence: any = evidenceById.get(link.evidence_id);
              return <span key={`${cause.id}-${link.evidence_id}`} className="linked-evidence-chip">{link.stance} · {evidence?.summary ?? link.evidence_id}</span>;
            })}</div>}
            <AIField label="To confirm this cause, obtain" value={(cause.to_confirm ?? []).join('\n')} provenance={cause} aiValue={(cause.ai_value?.to_confirm ?? []).join('\n')} multiline disabled={readOnly} onChange={(value) => dispatch(editItem({ id: cause.id, field: 'to_confirm', value: value.split('\n').filter(Boolean) }))} />
            {cause.confidence?.reasons?.length > 0 && <details className="confidence-reasons"><summary>Why this confidence?</summary><ul>{cause.confidence.reasons.map((reason: string) => <li key={reason}>{reason}</li>)}</ul></details>}

            {actorRole === 'Investigator' && !readOnly && !reviewed && <div className="disposition-controls">
              <div><span className="eyebrow">INVESTIGATOR DISPOSITION</span><Text size="xs" c="dimmed">Pursue the hypothesis or dismiss it with a reason.</Text></div>
              {disposition.value && <Badge color={disposition.value === 'pursue' ? 'blue' : 'gray'} variant="light">{disposition.value === 'pursue' ? 'Pursuing' : 'Dismissed'}</Badge>}
              <Button size="xs" variant={disposition.value === 'pursue' ? 'light' : 'default'} onClick={() => setDisposition(cause.id, 'pursue', null)}>Pursue</Button>
              <Button size="xs" variant="default" onClick={() => { setDismissCauseId(cause.id); setDismissReason(disposition.reason ?? ''); }}>Dismiss…</Button>
              {disposition.reason && <span className="disposition-reason">Reason: {disposition.reason}</span>}
            </div>}

            {actorRole === 'QA Reviewer' && <div className="qa-controls">
              <div><span className="eyebrow">QA REVIEW</span><Text size="xs" c="dimmed">A documented QA decision is required for status changes.</Text></div>
              {reviewed ? <div className="review-record"><Badge color={cause.status === 'confirmed' ? 'teal' : 'gray'} variant="light">{cause.status === 'confirmed' ? 'Confirmed by QA' : 'Ruled out by QA'}</Badge><span>{cause.review?.by} · {cause.review?.ts ? new Date(cause.review.ts).toLocaleString() : ''}</span><small>{cause.review?.justification}</small></div> : status !== 'submitted' ? <Text size="xs" c="dimmed">Submit this investigation before QA can confirm or rule out a cause.</Text> : <div className="qa-buttons"><Button size="xs" color="teal" disabled={!hasPrimarySupport} title={!hasPrimarySupport ? 'Confirmation requires located primary-record supporting evidence.' : undefined} onClick={() => { setTransitionTarget({ causeId: cause.id, to: 'confirmed' }); setTransitionReason(''); setActionError(null); }}>Confirm</Button><Button size="xs" color="gray" variant="light" onClick={() => { setTransitionTarget({ causeId: cause.id, to: 'ruled_out' }); setTransitionReason(''); setActionError(null); }}>Rule out</Button></div>}
            </div>}
          </article>;
        })}
      </div>

      <div className="subsection-heading"><div><span className="eyebrow">INVESTIGATION OPEN ITEMS</span><h3>Evidence and information gaps</h3></div><span className="soft-note">Gaps may be linked to specific causes</span></div>
      <div className="gap-list">
        {gaps.map((gap: any) => <article className={`gap-card ${gap.kind}`} key={gap.id}>
          <div className="gap-card-top"><Badge size="xs" color={gap.kind === 'missing_evidence' ? 'orange' : 'gray'} variant="light">{String(gap.kind ?? 'open_question').replaceAll('_', ' ')}</Badge><ItemProvenance item={gap} /></div>
          <AIField label="Open item" value={gap.text} provenance={gap} aiValue={gap.ai_value?.text} multiline disabled={readOnly} onChange={(value) => dispatch(editItem({ id: gap.id, field: 'text', value }))} />
          {gap.related_cause_ids?.length > 0 && <Text size="xs" c="dimmed">Related cause IDs: {gap.related_cause_ids.join(', ')}</Text>}
          <Checkbox checked={Boolean(gap.obtained)} disabled={readOnly} label="Evidence or information obtained" onChange={(event) => dispatch(editItem({ id: gap.id, field: 'obtained', value: event.currentTarget.checked }))} />
        </article>)}
        {gaps.length === 0 && <div className="empty-inline">No open items were identified.</div>}
      </div>

      <ConclusionSection locked={readOnly} />

      <Modal opened={Boolean(dismissCauseId)} onClose={() => setDismissCauseId(null)} title="Dismiss cause hypothesis" centered>
        <Text size="sm" c="dimmed" mb="sm">Record why the investigation will not pursue this cause.</Text>
        <Textarea label="Dismissal reason" value={dismissReason} onChange={(event) => setDismissReason(event.currentTarget.value)} minRows={3} required />
        <div className="modal-actions"><Button variant="default" onClick={() => setDismissCauseId(null)}>Cancel</Button><Button disabled={!dismissReason.trim()} onClick={() => { if (dismissCauseId) setDisposition(dismissCauseId, 'dismissed', dismissReason.trim()); setDismissCauseId(null); }}>Save disposition</Button></div>
      </Modal>
      <Modal opened={Boolean(transitionTarget)} onClose={() => setTransitionTarget(null)} title={transitionTarget?.to === 'confirmed' ? 'Confirm cause' : 'Rule out cause'} centered>
        <Text size="sm" c="dimmed" mb="sm">This QA decision will be recorded in the server audit history.</Text>
        <Textarea label="QA justification" value={transitionReason} onChange={(event) => setTransitionReason(event.currentTarget.value)} minRows={3} required />
        {actionError && <div className="inline-error" role="alert">{actionError}</div>}
        <div className="modal-actions"><Button variant="default" onClick={() => setTransitionTarget(null)}>Cancel</Button><Button loading={saving} disabled={!transitionReason.trim()} onClick={() => void saveTransition()}>{transitionTarget?.to === 'confirmed' ? 'Confirm cause' : 'Rule out cause'}</Button></div>
      </Modal>
    </div>
  );
}

function ConclusionSection({ locked }: { locked: boolean }) {
  const dispatch = useDispatch<AppDispatch>();
  const conclusion = useSelector((state: RootState) => state.investigation.analysis.rca_conclusion ?? {});
  const suggestion = useSelector((state: RootState) => state.investigation.analysis.rca_conclusion_suggestion);
  const chooseSuggestion = () => {
    if (!suggestion) return;
    dispatch(editAnalysisField({ path: 'rca_conclusion.value', value: suggestion.value ?? null }));
    dispatch(editAnalysisField({ path: 'rca_conclusion.justification', value: suggestion.justification ?? '' }));
    dispatch(editAnalysisField({ path: 'rca_conclusion.interim_controls', value: suggestion.interim_controls ?? '' }));
  };
  return <section className="conclusion-panel" id="rca-conclusion">
    <div className="subsection-heading"><div><span className="eyebrow">INVESTIGATOR SETS THE CONCLUSION</span><h3>RCA conclusion</h3></div></div>
    {suggestion && <div className="conclusion-suggestion"><div><Badge color="violet" variant="light">AI suggestion</Badge><Text size="xs" mt={5}>{suggestion.value?.replaceAll('_', ' ') ?? 'No conclusion suggested'}</Text><Text size="xs" c="dimmed" mt={3}>{suggestion.justification}</Text></div><Button size="xs" variant="light" disabled={locked} onClick={chooseSuggestion}>Use suggestion</Button></div>}
    <div className="field-grid two-col">
      <Select label="Conclusion" placeholder="Choose a conclusion" data={[
        { value: 'confirmed', label: 'Confirmed' }, { value: 'most_probable', label: 'Most probable' }, { value: 'not_determined', label: 'Not determined' },
      ]} value={conclusion.value ?? null} disabled={locked} onChange={(value) => dispatch(editAnalysisField({ path: 'rca_conclusion.value', value }))} />
      <Textarea label="Justification" value={conclusion.justification ?? ''} disabled={locked} minRows={2} autosize onChange={(event) => dispatch(editAnalysisField({ path: 'rca_conclusion.justification', value: event.currentTarget.value }))} />
      {conclusion.value !== 'confirmed' && <Textarea label="Interim risk controls" value={conclusion.interim_controls ?? ''} disabled={locked} minRows={2} autosize onChange={(event) => dispatch(editAnalysisField({ path: 'rca_conclusion.interim_controls', value: event.currentTarget.value }))} />}
    </div>
  </section>;
}
