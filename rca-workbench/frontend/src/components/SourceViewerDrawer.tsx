import { useEffect, useState } from 'react';
import { Drawer, Text } from '@mantine/core';
import { getDocument, type Actor } from '../api/client';

export type SourceLocation = { char_start?: number | null; char_end?: number | null; page?: number | null };

export function SourceViewerDrawer({
  opened, runId, filename, location, actor, onClose,
}: {
  opened: boolean; runId: string | null; filename?: string | null; location: SourceLocation | null; actor?: Actor; onClose: () => void;
}) {
  const [text, setText] = useState('');
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!opened || !runId) return;
    let cancelled = false;
    getDocument(runId, actor).then((result) => {
      if (!cancelled) { setText(result.text); setError(null); }
    }).catch((reason: Error) => {
      if (!cancelled) setError(reason.message);
    });
    return () => { cancelled = true; };
  }, [opened, runId, actor?.actorName, actor?.actorRole]);

  const start = Math.max(0, location?.char_start ?? 0);
  const end = Math.min(text.length, location?.char_end ?? start);
  const hasSpan = end > start && start < text.length;
  return (
    <Drawer opened={opened} onClose={onClose} position="right" size="lg" title="Extracted source text">
      <Text size="xs" c="dimmed" mb="sm">{filename ?? 'Normalized source'}{location?.page ? ` · page ${location.page}` : ''}</Text>
      {error && <Text c="red" size="sm">{error}</Text>}
      {!error && <pre className="source-document">{hasSpan ? <>{text.slice(0, start)}<mark>{text.slice(start, end)}</mark>{text.slice(end)}</> : text || 'Source text is not available yet.'}</pre>}
    </Drawer>
  );
}
