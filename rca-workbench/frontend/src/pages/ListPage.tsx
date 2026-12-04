import { useEffect, useState } from 'react';
import { Badge, Button, Text, Title } from '@mantine/core';
import { listInvestigations, getInvestigation, type Actor, type InvestigationSummary, type SavedInvestigation } from '../api/client';

export function ListPage({ actor, onBack, onNew, onOpen }: {
  actor: Actor; onBack: () => void; onNew: () => void; onOpen: (record: SavedInvestigation) => void;
}) {
  const [items, setItems] = useState<InvestigationSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refresh = () => {
    setLoading(true);
    listInvestigations(actor).then((result) => { setItems(result.items); setError(null); })
      .catch((reason: Error) => setError(reason.message)).finally(() => setLoading(false));
  };
  useEffect(refresh, [actor.actorName, actor.actorRole]);

  const openRecord = async (id: string) => {
    try { onOpen(await getInvestigation(id, actor)); }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not open the investigation.'); }
  };

  return <div className="list-page">
    <header className="list-header"><div className="brand-lockup"><div className="brand-mark">R</div><div><span className="eyebrow">QUALITY SYSTEMS · API MANUFACTURING</span><Title order={2}>Investigations</Title><Text size="sm" c="dimmed">RCA drafts and submissions for QA review.</Text></div></div><div className="list-actions"><Button variant="default" onClick={onBack}>RCA Workbench</Button><Button onClick={onNew}>New investigation</Button></div></header>
    <main className="investigation-list-main">
      <div className="list-title-row"><div><span className="eyebrow">ROOT CAUSE ANALYSIS</span><h2>Investigation register</h2></div><Button size="xs" variant="subtle" onClick={refresh} loading={loading}>Refresh</Button></div>
      {error && <div className="inline-error" role="alert">{error}</div>}
      {loading && <div className="empty-inline">Loading investigations…</div>}
      {!loading && !error && items.length === 0 && <div className="list-empty"><div className="empty-symbol">R</div><h3>No RCA investigations saved</h3><p>Analyze a source and save a draft to add it to this register.</p><Button onClick={onNew}>Start an investigation</Button></div>}
      {!loading && items.length > 0 && <div className="investigation-table-wrap"><table className="investigation-table"><thead><tr><th>RCA number</th><th>Status</th><th>Product / batch</th><th>Equipment</th><th>Deviation type</th><th>Updated</th><th></th></tr></thead><tbody>
        {items.map((item) => <tr key={item.id} onClick={() => void openRecord(item.id)} tabIndex={0} onKeyDown={(event) => { if (event.key === 'Enter') void openRecord(item.id); }}>
          <td><b>{item.rca_no}</b></td><td><Badge color={item.status === 'submitted' ? 'teal' : 'gray'} variant="light">{item.status === 'submitted' ? 'Submitted for QA' : 'Draft'}</Badge></td>
          <td>{item.product ?? 'Product not set'}<small>{item.batch_no ?? 'Batch not set'}</small></td><td>{item.equipment_id ?? '—'}</td>
          <td>{item.deviation_type?.replaceAll('_', ' ') ?? '—'}</td><td>{item.updated_at ? new Date(item.updated_at).toLocaleDateString() : '—'}</td><td><span className="open-arrow">Open →</span></td>
        </tr>)}
      </tbody></table></div>}
      <div className="list-boundary-note">RCA review ends at QA submission. CAPA execution and effectiveness monitoring stay in the CAPA system.</div>
    </main>
  </div>;
}
