import { useEffect, useMemo, useState } from 'react';
import { Badge, Button, Modal, Paper, Select, Text, TextInput, Title } from '@mantine/core';
import { useDispatch, useSelector } from 'react-redux';
import type { AppDispatch, RootState } from '../app/store';
import { ApiError, getInvestigation, getRecurrence, saveInvestigation, submitInvestigation, transitionCause, type RecurrenceMatch, type SubmitBlocker } from '../api/client';
import { useRunStream } from '../hooks/useRunStream';
import { setActorName, setActorRole, type ActorRole } from '../features/session/sessionSlice';
import { savedDraft, loadSaved } from '../features/investigation/investigationSlice';
import { OverviewSection } from '../features/investigation/OverviewSection';
import { EvidenceSection } from '../features/investigation/EvidenceSection';
import { InvestigationSection } from '../features/investigation/InvestigationSection';
import { CausesSection } from '../features/investigation/CausesSection';
import { CapaSection } from '../features/investigation/CapaSection';
import { AiPanel } from '../features/ai/AiPanel';
import { SourceViewerDrawer, type SourceLocation } from '../components/SourceViewerDrawer';
import { AuditPanel } from '../components/AuditPanel';

const sections = [
  { id: 'overview', label: 'Overview', running: ['ground_and_gap'], count: (analysis: any) => analysis.source_deviation?.product ? 1 : 0 },
  { id: 'evidence', label: 'Evidence', running: ['ground_and_gap'], count: (analysis: any) => analysis.evidence?.length ?? 0 },
  { id: 'investigation', label: 'Investigation', running: ['investigate'], count: (analysis: any) => analysis.why_chain?.steps?.length ?? 0 },
  { id: 'causes', label: 'Root causes & gaps', running: ['investigate', 'validate'], count: (analysis: any) => analysis.causes?.length ?? 0 },
  { id: 'capa', label: 'Proposed CAPA', running: ['capa'], count: (analysis: any) => analysis.capa?.length ?? 0 },
];

function provenanceCounts(analysis: any, scalar: Record<string, any>) {
  let ai = Object.values(scalar).filter((value: any) => value.origin === 'ai').length;
  let edited = Object.values(scalar).filter((value: any) => value.origin === 'ai_edited').length;
  const visibleLeaves = (value: any): number => {
    if (Array.isArray(value)) return value.reduce((sum, child) => sum + visibleLeaves(child), 0);
    if (value && typeof value === 'object') return Object.entries(value).reduce((sum, [key, child]) => sum + (['id', 'origin', 'ai_value', 'source_span', 'evidence_ids', 'cause_ids', 'systemic_links', 'review'].includes(key) ? 0 : visibleLeaves(child)), 0);
    return value == null || value === '' ? 0 : 1;
  };
  const compareLeaves = (current: any, original: any): { ai: number; edited: number } => {
    if (Array.isArray(current)) return current.reduce((sum, child, index) => { const next = compareLeaves(child, original?.[index]); return { ai: sum.ai + next.ai, edited: sum.edited + next.edited }; }, { ai: 0, edited: 0 });
    if (current && typeof current === 'object') return Object.entries(current).reduce((sum, [key, child]) => {
      if (['id', 'origin', 'ai_value', 'source_span', 'evidence_ids', 'cause_ids', 'systemic_links', 'review'].includes(key)) return sum;
      const next = compareLeaves(child, original?.[key]);
      return { ai: sum.ai + next.ai, edited: sum.edited + next.edited };
    }, { ai: 0, edited: 0 });
    if (current == null || current === '') return { ai: 0, edited: 0 };
    return JSON.stringify(current) === JSON.stringify(original) ? { ai: 1, edited: 0 } : { ai: 0, edited: 1 };
  };
  const walk = (value: any) => {
    if (Array.isArray(value)) { value.forEach(walk); return; }
    if (!value || typeof value !== 'object') return;
    if (value.origin === 'ai') { ai += visibleLeaves(value); return; }
    if (value.origin === 'ai_edited') {
      const original = value.ai_value && typeof value.ai_value === 'object' ? value.ai_value : null;
      const counts = original ? compareLeaves(value, original) : { ai: 0, edited: visibleLeaves(value) };
      ai += counts.ai; edited += counts.edited; return;
    }
    Object.values(value).forEach(walk);
  };
  walk(analysis);
  return { ai, edited };
}

export function WorkbenchPage({ onOpenList }: { onOpenList: () => void }) {
  useRunStream();
  const dispatch = useDispatch<AppDispatch>();
  const investigation = useSelector((state: RootState) => state.investigation);
  const aiRun = useSelector((state: RootState) => state.aiRun);
  const actorRole = useSelector((state: RootState) => state.session.actorRole);
  const actorName = useSelector((state: RootState) => state.session.actorName);
  const actor = { actorName, actorRole };
  const [followAi, setFollowAi] = useState(true);
  const [activeSection, setActiveSection] = useState('overview');
  const [saveMessage, setSaveMessage] = useState<string | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [viewerOpen, setViewerOpen] = useState(false);
  const [sourceLocation, setSourceLocation] = useState<SourceLocation | null>(null);
  const [auditRefresh, setAuditRefresh] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [blockers, setBlockers] = useState<SubmitBlocker[]>([]);
  const [blockerModalOpen, setBlockerModalOpen] = useState(false);
  const [recurrences, setRecurrences] = useState<RecurrenceMatch[]>([]);
  const counts = useMemo(() => provenanceCounts(investigation.analysis, investigation.scalarProvenance), [investigation.analysis, investigation.scalarProvenance]);
  const quotes = investigation.analysis.evidence ?? [];
  const verified = quotes.filter((item: any) => ['verified', 'fuzzy'].includes(item.quote_status)).length;
  const locked = !investigation.runId && !investigation.savedId;
  const equipmentId = investigation.analysis.source_deviation?.equipment_id ?? null;
  const product = investigation.analysis.source_deviation?.product ?? null;
  const deviationType = investigation.analysis.deviation_type ?? null;

  useEffect(() => {
    let active = true;
    if ((!investigation.runId && !investigation.savedId) || (!equipmentId && !(product && deviationType))) {
      setRecurrences([]);
      return () => { active = false; };
    }
    getRecurrence({ equipmentId, product, deviationType, excludeId: investigation.savedId }, actor)
      .then((result) => { if (active) setRecurrences(result.items); })
      .catch(() => { if (active) setRecurrences([]); });
    return () => { active = false; };
  }, [investigation.runId, investigation.savedId, equipmentId, product, deviationType, actor.actorName, actor.actorRole]);

  useEffect(() => {
    if (!followAi || !investigation.lastPatched) return;
    const sectionId = investigation.lastPatched === 'warnings' ? 'causes' : investigation.lastPatched;
    setActiveSection(sectionId);
    document.getElementById(`section-${sectionId}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }, [followAi, investigation.lastPatched]);

  const openSource = (location: SourceLocation) => {
    setSourceLocation(location);
    setViewerOpen(true);
  };

  const persistDraft = async () => {
    const result = await saveInvestigation({
        analysis: investigation.analysis,
        scalar_provenance: investigation.scalarProvenance,
        run_id: investigation.runId,
      }, investigation.savedId, actor);
    const reloaded = await getInvestigation(result.id, actor);
    dispatch(loadSaved(reloaded));
    dispatch(savedDraft());
    setAuditRefresh((value) => value + 1);
    return reloaded;
  };

  const save = async () => {
    setSaving(true); setSaveMessage(null); setSaveError(null);
    try {
      const reloaded = await persistDraft();
      setSaveMessage(`Saved and reloaded ${reloaded.rca_no} from PostgreSQL.`);
    } catch (error) {
      setSaveError(error instanceof Error ? error.message : 'Could not save the draft.');
    } finally {
      setSaving(false);
    }
  };

  const submit = async () => {
    setSubmitting(true); setSaveError(null); setSaveMessage(null); setBlockers([]);
    try {
      const saved = investigation.savedId && !investigation.dirty ? await getInvestigation(investigation.savedId, actor) : await persistDraft();
      const submitted = await submitInvestigation(saved.id, actor);
      dispatch(loadSaved(submitted));
      setAuditRefresh((value) => value + 1);
      setSaveMessage(`${submitted.rca_no} submitted for QA review.`);
    } catch (error) {
      if (error instanceof ApiError && error.code === 'submit_blocked') {
        setBlockers(error.blockers);
        setBlockerModalOpen(true);
      } else {
        setSaveError(error instanceof Error ? error.message : 'Could not submit the investigation.');
      }
    } finally {
      setSubmitting(false);
    }
  };

  const qaTransition = async (causeId: string, to: 'confirmed' | 'ruled_out', justification: string) => {
    if (!investigation.savedId) throw new Error('Save and submit the investigation before QA review.');
    const updated = await transitionCause(investigation.savedId, causeId, to, justification, actor);
    dispatch(loadSaved(updated));
    setAuditRefresh((value) => value + 1);
    setSaveMessage(`Cause ${to === 'confirmed' ? 'confirmed' : 'ruled out'} by QA Reviewer.`);
  };

  const followBlocker = (blocker: SubmitBlocker) => {
    const id = blocker.item_id;
    const element = id ? document.getElementById(`cause-${id}`) ?? document.getElementById(`capa-${id}`) : null;
    const sectionId = blocker.path.includes('capa') ? 'capa' : blocker.path.includes('evidence') ? 'evidence' : blocker.path.includes('why_chain') ? 'investigation' : 'causes';
    const target = element ?? document.getElementById(blocker.path.includes('rca_conclusion') ? 'rca-conclusion' : `section-${sectionId}`);
    setActiveSection(sectionId);
    setBlockerModalOpen(false);
    target?.scrollIntoView({ behavior: 'smooth', block: 'center' });
  };

  const warnings = [...(investigation.analysis.warnings ?? []), ...aiRun.warnings]
    .filter((item: any, index: number, all: any[]) => all.findIndex((candidate) => candidate.code === item.code && candidate.message === item.message) === index);

  return (
    <div className="workbench">
      <header className="topbar">
        <div className="brand-lockup"><div className="brand-mark">R</div><div><Text size="xs" fw={700} c="dimmed" className="eyebrow">QUALITY SYSTEMS · API MANUFACTURING</Text><div className="brand-title-row"><Title order={3}>RCA Workbench</Title><Badge variant="light" color={investigation.status === 'submitted' ? 'teal' : 'gray'}>{investigation.rcaNo ?? 'Draft investigation'} · {investigation.status}</Badge></div></div></div>
        <div className="header-metrics" aria-live="polite"><span><b>{counts.ai}</b> AI-filled</span><span><b>{counts.edited}</b> Edited</span><span><b>{verified}/{quotes.length}</b> Quotes verified</span></div>
        <div className="header-actions">
          <Button variant="subtle" size="xs" onClick={onOpenList}>Investigations</Button>
          <div className="acting-as"><Text size="xs" c="dimmed">ACTING AS</Text><div className="actor-fields"><Select aria-label="Acting as role" data={['Investigator', 'QA Reviewer']} value={actorRole} onChange={(value) => value && dispatch(setActorRole(value as ActorRole))} allowDeselect={false} size="xs" w={130} /><TextInput aria-label="Actor name" value={actorName} onChange={(event) => dispatch(setActorName(event.currentTarget.value))} size="xs" w={120} /></div></div>
          <Button variant="default" onClick={() => void save()} disabled={locked || saving || investigation.status === 'submitted' || (!investigation.dirty && Boolean(investigation.savedId))} loading={saving}>Save draft</Button>
          <Button onClick={() => void submit()} disabled={locked || submitting || investigation.status === 'submitted' || actorRole !== 'Investigator'} loading={submitting} title={actorRole !== 'Investigator' ? 'Switch to Investigator to submit.' : undefined}>Submit for QA review</Button>
        </div>
      </header>

      <div className="workspace-grid">
        <aside className="outline-rail" aria-label="Investigation sections">
          <Text size="xs" fw={700} c="dimmed" className="eyebrow">INVESTIGATION</Text>
          <nav className="outline-list">{sections.map((section, index) => {
            const running = section.running.includes(aiRun.activeNode ?? '');
            const count = section.count(investigation.analysis);
            return <button className={`outline-item ${activeSection === section.id ? 'active' : ''}`} key={section.id} type="button" onClick={() => { setActiveSection(section.id); document.getElementById(`section-${section.id}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' }); }}>
              <span className={`outline-dot ${running ? 'running' : count ? 'filled' : ''}`}>{count && !running ? '✓' : ''}</span><span>{section.label}</span>{count > 0 && <small>{count}</small>}{index === 0 && locked && <i>new</i>}
            </button>;
          })}</nav>
          <button type="button" className={`follow-toggle ${followAi ? 'on' : ''}`} aria-pressed={followAi} onClick={() => setFollowAi((value) => !value)}><span className="toggle-dot" /> Follow AI <span>{followAi ? 'On' : 'Off'}</span></button>
          <div className="rail-note"><Text size="xs" fw={600}>Human review stays in control</Text><Text size="xs" c="dimmed" mt={4}>AI suggestions never replace a human edit or confirm a cause.</Text></div>
        </aside>

        <main className="form-column">
          <Paper className="context-banner" radius="md" p="md"><div className="banner-icon">i</div><div><Text size="sm" fw={600}>Source deviation · reference only</Text><Text size="xs" c="dimmed" mt={3}>This workbench produces an RCA for review. Deviation lifecycle and CAPA execution stay in their own systems.</Text></div></Paper>
          {recurrences.length > 0 && <div className="recurrence-stack" aria-label="Similar prior investigations">{recurrences.map((item) => <div className="recurrence-banner" key={item.id}><div className="recurrence-icon" aria-hidden="true">↻</div><div><b>Recurrence signal · similar event {item.rca_no} {item.months_ago} month{item.months_ago === 1 ? '' : 's'} ago</b><span>Matched on {item.matched_on}. Prior CAPA: “{item.capa_summary}” Consider whether its effectiveness should be reopened.</span></div></div>)}</div>}
          {locked && <div className="start-callout"><div className="empty-symbol">↳</div><div><b>Start here: add a source in the AI panel</b><span>The review form is intentionally empty until a document or text is analyzed.</span></div></div>}
          {warnings.length > 0 && <div className="warning-stack" aria-live="polite">{warnings.map((warning: any, index: number) => <div className="warning-banner" key={`${warning.code}-${index}`}><span aria-hidden="true">⚠</span><div><b>{warning.code?.replaceAll('_', ' ') ?? 'Review note'}</b><span>{warning.message}</span></div></div>)}</div>}
          {saveMessage && <div className="save-message" role="status">✓ {saveMessage}</div>}
          {saveError && <div className="run-error" role="alert">{saveError}</div>}

          <section id="section-overview" className={`form-section ${locked ? 'locked' : ''}`}><SectionHeading number="01" title="Overview" status={locked ? 'Waiting for source' : 'Review suggested details'} /><OverviewSection locked={locked || investigation.status === 'submitted'} onViewSource={openSource} /></section>
          <section id="section-evidence" className={`form-section ${locked ? 'locked' : ''}`}><SectionHeading number="02" title="Evidence & chronology" status={`${investigation.analysis.evidence?.length ?? 0} source items`} /><EvidenceSection onViewSource={openSource} /></section>
          <section id="section-investigation" className={`form-section ${locked ? 'locked' : ''}`}><SectionHeading number="03" title="Investigation" status="5 Whys · 6M" /><InvestigationSection locked={locked || investigation.status === 'submitted'} /></section>
          <section id="section-causes" className={`form-section ${locked ? 'locked' : ''}`}><SectionHeading number="04" title="Root causes & gaps" status={`${investigation.analysis.causes?.length ?? 0} hypotheses`} /><CausesSection locked={locked} status={investigation.status} actorRole={actorRole} onTransition={qaTransition} /></section>
          <section id="section-capa" className={`form-section ${locked ? 'locked' : ''}`}><SectionHeading number="05" title="Proposed CAPA" status="Handoff" /><CapaSection locked={locked || investigation.status === 'submitted'} /></section>
          <AuditPanel investigationId={investigation.savedId} actor={actor} refreshKey={auditRefresh} />
        </main>

        <AiPanel />
      </div>
      <footer className="app-footer"><Text size="xs" c="dimmed">RCA INVESTIGATION · {investigation.savedId ? 'DRAFT SAVED' : 'DRAFT'}</Text><Text size="xs" c="dimmed">CAPA execution and effectiveness tracking remain in the CAPA system.</Text></footer>
      <SourceViewerDrawer opened={viewerOpen} runId={investigation.runId} location={sourceLocation} actor={actor} onClose={() => setViewerOpen(false)} />
      <Modal opened={blockerModalOpen} onClose={() => setBlockerModalOpen(false)} title="Resolve submission blockers" centered>
        <Text size="sm" c="dimmed" mb="sm">The draft was saved, but these items need attention before QA submission.</Text>
        <div className="blocker-list">{blockers.map((blocker, index) => <button type="button" className="blocker-link" key={`${blocker.path}-${index}`} onClick={() => followBlocker(blocker)}><span>{blocker.message}</span><small>{blocker.path}</small><b>Go to field →</b></button>)}</div>
      </Modal>
    </div>
  );
}

function SectionHeading({ number, title, status }: { number: string; title: string; status: string }) {
  return <div className="section-heading"><div><Text size="xs" fw={700} c="dimmed" className="eyebrow">SECTION {number}</Text><Title order={2} mt={4}>{title}</Title></div><Badge color="gray" variant="light">{status}</Badge></div>;
}
