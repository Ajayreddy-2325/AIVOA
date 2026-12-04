import { useDispatch, useSelector } from 'react-redux';
import { Text } from '@mantine/core';
import type { AppDispatch, RootState } from '../../app/store';
import { editScalar } from './investigationSlice';
import { AIField } from '../../components/AIField';
import type { SourceLocation } from '../../components/SourceViewerDrawer';

const sourceFields = [
  ['deviation_ref', 'Deviation reference'], ['title', 'Title'], ['product', 'Product'], ['batch_no', 'Batch number'],
  ['stage', 'Process stage'], ['equipment_id', 'Equipment ID'], ['occurred_at', 'Occurred at'], ['reported_by', 'Reported by'],
  ['description', 'Description'],
] as const;
const impactFields = [
  ['other_batches', 'Other batches'], ['product_quality', 'Product quality'], ['validation_state', 'Validation state'],
  ['stability', 'Stability'], ['regulatory_filing', 'Regulatory filing'], ['market_status', 'Market status'],
  ['batch_disposition_status', 'Batch disposition'],
] as const;

export function OverviewSection({ locked, onViewSource }: { locked: boolean; onViewSource: (location: SourceLocation) => void }) {
  const dispatch = useDispatch<AppDispatch>();
  const { analysis, scalarProvenance } = useSelector((state: RootState) => state.investigation);
  const source = analysis.source_deviation;
  const field = (path: string, label: string, value: unknown, multiline = false) => (
    <AIField key={path} label={label} value={value} provenance={scalarProvenance[path]} multiline={multiline} disabled={locked}
      onChange={(next) => dispatch(editScalar({ path, value: path === 'source_deviation.immediate_actions' ? next.split('\n').filter(Boolean) : next || null }))} onViewSource={onViewSource} />
  );

  return (
    <div className="section-stack">
      <div className="reference-label"><span>QMS reference</span><b>RCA consumes a deviation reference; it does not manage the deviation lifecycle.</b></div>
      <div className="field-grid">
        {sourceFields.map(([key, label]) => field(`source_deviation.${key}`, label, source[key], key === 'description'))}
        {field('source_deviation.immediate_actions', 'Immediate correction / containment', source.immediate_actions, true)}
      </div>
      <div className="subsection-heading"><div><span className="eyebrow">SITE-DEFINED</span><h3>Classification suggestion</h3></div><span className="soft-note">QA decides the final classification</span></div>
      <div className="field-grid two-col">
        {field('classification.suggested', 'Suggested severity', analysis.classification?.suggested)}
        {field('classification.rationale', 'Rationale', analysis.classification?.rationale, true)}
        {field('deviation_type', 'Deviation type', analysis.deviation_type)}
        {analysis.deviation_type === 'oos_result' && field('lab_investigation_outcome', 'Phase I laboratory status', analysis.lab_investigation_outcome)}
      </div>
      <div className="subsection-heading"><div><span className="eyebrow">INITIAL ASSESSMENT</span><h3>Potential impact</h3></div></div>
      <div className="field-grid two-col">
        {impactFields.map(([key, label]) => field(`impact.${key}`, label, analysis.impact?.[key], true))}
        {field('problem_statement', 'Problem statement', analysis.problem_statement, true)}
      </div>
      {locked && <Text size="xs" c="dimmed">Run an analysis to populate these review fields.</Text>}
    </div>
  );
}
