import { Badge, Button, Text } from '@mantine/core';
import { useSelector } from 'react-redux';
import type { RootState } from '../../app/store';
import type { SourceLocation } from '../../components/SourceViewerDrawer';

function QuoteStatus({ status }: { status: string }) {
  const values: Record<string, { icon: string; color: string; label: string }> = {
    verified: { icon: '✓', color: 'teal', label: 'Verified quote' },
    fuzzy: { icon: '≈', color: 'yellow', label: 'Fuzzy match' },
    unverified: { icon: '×', color: 'red', label: 'Unverified quote' },
  };
  const item = values[status] ?? values.unverified;
  return <Badge color={item.color} variant="light" leftSection={<span aria-hidden="true">{item.icon}</span>}>{item.label}</Badge>;
}

export function EvidenceSection({ onViewSource }: { onViewSource: (location: SourceLocation) => void }) {
  const { analysis } = useSelector((state: RootState) => state.investigation);
  const evidence = analysis.evidence ?? [];
  const chronology = analysis.chronology ?? [];
  return (
    <div className="section-stack">
      <div className="section-intro">
        <p>Source location and evidence type are shown separately. A quote in a narrative report is not a primary record.</p>
        <span>{evidence.filter((item: any) => ['verified', 'fuzzy'].includes(item.quote_status)).length} / {evidence.length} located</span>
      </div>
      {evidence.length === 0 && <div className="empty-inline">Evidence extracted from the source will appear here.</div>}
      <div className="evidence-list">
        {evidence.map((item: any) => (
          <article className="evidence-card" key={item.id}>
            <div className="evidence-topline">
              <span className="record-kind">{item.kind ?? 'Source record'}</span>
              <div className="evidence-badges">
                <Badge variant="outline" color={item.nature === 'primary_record' ? 'blue' : 'gray'}>{item.nature === 'primary_record' ? 'Primary record' : 'Narrative'}</Badge>
                <QuoteStatus status={item.quote_status} />
              </div>
            </div>
            <Text fw={600} size="sm">{item.summary}</Text>
            {item.quote && <blockquote>“{item.quote}”</blockquote>}
            <div className="evidence-bottomline">
              <span>{item.page ? `Page ${item.page}` : 'Page not available'}</span>
              {typeof item.char_start === 'number' && typeof item.char_end === 'number' && <Button size="compact-xs" variant="subtle" onClick={() => onViewSource(item)}>View in source</Button>}
            </div>
          </article>
        ))}
      </div>
      <div className="subsection-heading"><div><span className="eyebrow">EVENT SEQUENCE</span><h3>Chronology</h3></div><span className="soft-note">Read-only source summary</span></div>
      {chronology.length ? <ol className="timeline-list">{chronology.map((event: any) => <li key={event.id}><time>{event.when ?? 'Time not stated'}</time><span>{event.event}</span></li>)}</ol> : <div className="empty-inline">No dated events were grounded from this source.</div>}
    </div>
  );
}
