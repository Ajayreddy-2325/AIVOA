import { useEffect, useState } from 'react';
import { Badge, Button, Text } from '@mantine/core';
import { useDispatch, useSelector } from 'react-redux';
import type { AppDispatch, RootState } from '../../app/store';
import { AIField, ItemProvenance } from '../../components/AIField';
import {
  addFishboneItem, addWhyStep, deleteItem, editItem, promoteFishboneToCause,
  promoteWhyToCause, setRefineRequest,
} from './investigationSlice';
import { newHumanId } from './ids';
import { FISHBONE_CATEGORIES, FishboneSvg } from './FishboneSvg';

const humanBlame = /\b(operator error|human error|operator failed|analyst error|carelessness)\b/i;

export function InvestigationSection({ locked }: { locked: boolean }) {
  const dispatch = useDispatch<AppDispatch>();
  const investigation = useSelector((state: RootState) => state.investigation);
  const { analysis, runId } = investigation;
  const steps = analysis.why_chain?.steps ?? [];
  const evidence = analysis.evidence ?? [];
  const [selectedFishboneId, setSelectedFishboneId] = useState<string | null>(null);

  useEffect(() => {
    if (!selectedFishboneId) return;
    document.getElementById(`fishbone-row-${selectedFishboneId}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' });
  }, [selectedFishboneId]);

  const evidenceToggle = (step: any, evidenceId: string) => {
    const ids = step.evidence_ids ?? [];
    const next = ids.includes(evidenceId) ? ids.filter((id: string) => id !== evidenceId) : [...ids, evidenceId];
    dispatch(editItem({ id: step.id, field: 'evidence_ids', value: next }));
  };

  const promoteWhy = (step: any) => dispatch(promoteWhyToCause({ causeId: newHumanId(), stepId: step.id }));

  return (
    <div className="section-stack">
      <div className="section-intro"><p>Follow one cause chain to the system control. Insert, edit, or remove steps; evidence links stay attached by stable ID.</p><Badge variant="light" color="violet">{steps.length} why steps</Badge></div>
      <div className="why-chain">
        {steps.map((step: any, index: number) => {
          const isLast = index === steps.length - 1;
          const alreadyPromoted = (analysis.causes ?? []).some((cause: any) => cause.statement === step.answer && cause.category === 'root');
          return <article className="why-card" id={`why-${step.id}`} key={step.id}>
            <div className="why-number">{index + 1}</div>
            <div className="why-content">
              <div className="why-card-top"><div className="item-title-row"><span className="eyebrow">WHY {index + 1}</span><ItemProvenance item={step} /></div><div className="why-actions">
                <Button size="xs" variant="subtle" disabled={locked} onClick={() => dispatch(addWhyStep({ id: newHumanId(), afterId: step.id }))}>Insert below</Button>
                <Button size="xs" variant="subtle" color="red" disabled={locked || steps.length <= 1} onClick={() => dispatch(deleteItem(step.id))}>Delete</Button>
              </div></div>
              <AIField label="Question" value={step.question} provenance={step} aiValue={step.ai_value?.question} disabled={locked} onChange={(value) => dispatch(editItem({ id: step.id, field: 'question', value }))} />
              <AIField label="Answer" value={step.answer} provenance={step} aiValue={step.ai_value?.answer} disabled={locked} multiline onChange={(value) => dispatch(editItem({ id: step.id, field: 'answer', value }))} />
              <div className="item-meta-row">{step.mapped_6m && <Badge size="xs" variant="outline">{step.mapped_6m}</Badge>}{step.is_systemic_last && <Badge size="xs" color="teal" variant="light">System-level control</Badge>}</div>
              {humanBlame.test(step.answer ?? '') && <div className="systemic-lint" role="note"><span aria-hidden="true">↗</span> Consider: why did the process or system permit this?</div>}
              <div className="why-evidence"><span className="eyebrow">LINKED EVIDENCE</span><div className="evidence-chip-list">
                {evidence.map((record: any) => <button key={record.id} type="button" className={`evidence-link-chip ${(step.evidence_ids ?? []).includes(record.id) ? 'selected' : ''}`} aria-pressed={(step.evidence_ids ?? []).includes(record.id)} disabled={locked} onClick={() => evidenceToggle(step, record.id)} title={record.quote || record.summary}>{(step.evidence_ids ?? []).includes(record.id) ? '✓ ' : ''}{record.summary}</button>)}
                {!evidence.length && <Text size="xs" c="dimmed">Evidence links will be available after source analysis.</Text>}
              </div></div>
              <div className="why-footer">
                <Button size="xs" variant="light" disabled={locked || !runId} onClick={() => dispatch(setRefineRequest(`Redo the 5 Whys from Why ${index + 1} onward. Keep the chain connected to the source evidence. Focus on: `))}>Regenerate from here with AI</Button>
                {isLast && <div className="last-why-actions"><Button size="xs" variant={step.is_systemic_last ? 'light' : 'subtle'} color="teal" disabled={locked || !step.answer?.trim()} onClick={() => dispatch(editItem({ id: step.id, field: 'is_systemic_last', value: !step.is_systemic_last }))}>{step.is_systemic_last ? 'System-level last step ✓' : 'Mark as system-level last step'}</Button><Button size="xs" variant="light" color="teal" disabled={locked || !step.answer?.trim() || alreadyPromoted} onClick={() => promoteWhy(step)}>Promote to root cause</Button></div>}
              </div>
            </div>
          </article>;
        })}
        {!steps.length && <div className="empty-inline">The five-Whys chain will appear after analysis.</div>}
        <Button variant="default" size="xs" disabled={locked} onClick={() => dispatch(addWhyStep({ id: newHumanId(), afterId: steps.at(-1)?.id }))}>+ Add a Why step</Button>
      </div>

      <div className="subsection-heading"><div><span className="eyebrow">ISHIKAWA · 6M</span><h3>Fishbone cause map</h3></div><span className="soft-note">Select a factor in the diagram to edit it below</span></div>
      <FishboneSvg
        fishbone={analysis.fishbone ?? {}}
        problem={analysis.problem_statement ?? ''}
        evidence={evidence}
        onSelect={setSelectedFishboneId}
        onMore={(category) => document.getElementById(`fishbone-category-${category}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' })}
      />
      <div className="fishbone-list">
        {FISHBONE_CATEGORIES.map((category) => {
          const items = analysis.fishbone?.[category] ?? [];
          return <section className="fishbone-category" id={`fishbone-category-${category}`} key={category}>
            <div className="fishbone-category-head"><div><h4>{category}</h4><span>{items.length} factors</span></div><Button size="xs" variant="subtle" disabled={locked} onClick={() => dispatch(addFishboneItem({ id: newHumanId(), category }))}>+ Add factor</Button></div>
            {items.length ? items.map((item: any, index: number) => <article id={`fishbone-row-${item.id}`} className={`fishbone-item ${selectedFishboneId === item.id ? 'selected' : ''}`} key={item.id} onFocus={() => setSelectedFishboneId(item.id)} onClick={() => setSelectedFishboneId(item.id)}>
              <div className="fishbone-item-heading"><span className="eyebrow">{category.toUpperCase()} {index + 1}</span><ItemProvenance item={item} /><Button size="xs" variant="subtle" color="red" disabled={locked} onClick={(event) => { event.stopPropagation(); dispatch(deleteItem(item.id)); }}>Delete</Button></div>
              <AIField label={`${category} factor`} value={item.text} provenance={item} aiValue={item.ai_value?.text} disabled={locked} onChange={(value) => dispatch(editItem({ id: item.id, field: 'text', value }))} />
              {!!item.evidence_ids?.length && <Text size="xs" c="dimmed">Linked evidence: {item.evidence_ids.map((id: string) => evidence.find((record: any) => record.id === id)?.summary ?? id).join(' · ')}</Text>}
              <Button className="promote-factor" size="xs" variant="light" color="teal" disabled={locked || !item.text?.trim()} onClick={(event) => { event.stopPropagation(); dispatch(promoteFishboneToCause({ causeId: newHumanId(), itemId: item.id, category })); }}>Promote to cause</Button>
            </article>) : <Text size="xs" c="dimmed">No factor identified</Text>}
          </section>;
        })}
      </div>
    </div>
  );
}
