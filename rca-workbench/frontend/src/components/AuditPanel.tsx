import { useEffect, useState } from 'react';
import { Badge, Button, Text } from '@mantine/core';
import { getAudit, type Actor, type AuditEventView } from '../api/client';

function formatValue(value: unknown) {
  if (value === null || value === undefined) return '—';
  const string = typeof value === 'string' ? value : JSON.stringify(value, null, 2);
  return string.length > 360 ? `${string.slice(0, 357)}…` : string;
}

export function AuditPanel({ investigationId, actor, refreshKey }: { investigationId: string | null; actor: Actor; refreshKey: number }) {
  const [events, setEvents] = useState<AuditEventView[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [reloadCount, setReloadCount] = useState(0);

  useEffect(() => {
    if (!investigationId) { setEvents([]); return; }
    let active = true;
    setLoading(true);
    getAudit(investigationId, actor).then((result) => {
      if (active) { setEvents(result.items); setError(null); }
    }).catch((reason: Error) => {
      if (active) setError(reason.message);
    }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [investigationId, actor.actorName, actor.actorRole, refreshKey, reloadCount]);

  return <section className="audit-panel" id="audit-history">
    <div className="audit-heading"><div><span className="eyebrow">SERVER-RECORDED HISTORY</span><h3>Audit history</h3><Text size="xs" c="dimmed">Shows initial AI suggestions alongside investigator and QA changes.</Text></div>{investigationId && <Button size="xs" variant="default" loading={loading} onClick={() => setReloadCount((count) => count + 1)}>Refresh</Button>}</div>
    {error && <div className="inline-error" role="alert">{error}</div>}
    {!investigationId && <div className="empty-inline">Save the draft to begin its audit history.</div>}
    {investigationId && !loading && events.length === 0 && !error && <div className="empty-inline">No saved changes yet.</div>}
    {events.length > 0 && <div className="audit-table-wrap"><table className="audit-table"><thead><tr><th>When</th><th>Change</th><th>From → to</th><th>Actor</th><th>Reason</th></tr></thead><tbody>
      {[...events].reverse().map((event) => <tr key={event.id}>
        <td>{event.ts ? new Date(event.ts).toLocaleString() : '—'}</td>
        <td><code>{event.json_path ?? '—'}</code>{event.item_id && <small>Item {event.item_id}</small>}</td>
        <td><div className="audit-values"><pre>{formatValue(event.old_value)}</pre><span>→</span><pre>{formatValue(event.new_value)}</pre></div></td>
        <td><b>{event.actor_name}</b><small>{event.actor_role} · <Badge size="xs" variant="light" color={event.actor_type === 'ai' ? 'violet' : 'gray'}>{event.actor_type}</Badge></small></td>
        <td>{event.reason ?? '—'}</td>
      </tr>)}
    </tbody></table></div>}
  </section>;
}
