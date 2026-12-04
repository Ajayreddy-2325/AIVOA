export const FISHBONE_CATEGORIES = ['People', 'Machine', 'Method', 'Material', 'Measurement', 'Environment'];

type FishboneItem = { id: string; text: string; evidence_ids?: string[] };
type FishboneSvgProps = {
  fishbone: Record<string, FishboneItem[]>;
  problem: string;
  evidence: any[];
  onSelect: (id: string) => void;
  onMore: (category: string) => void;
};

const categories = [
  { name: 'People', x: 210, side: 'top' },
  { name: 'Machine', x: 490, side: 'top' },
  { name: 'Method', x: 770, side: 'top' },
  { name: 'Material', x: 210, side: 'bottom' },
  { name: 'Measurement', x: 490, side: 'bottom' },
  { name: 'Environment', x: 770, side: 'bottom' },
] as const;

function wrap(text: string, limit: number, maxLines: number): string[] {
  const words = text.trim().split(/\s+/).filter(Boolean);
  const lines: string[] = [];
  let line = '';
  for (const word of words) {
    if (line && `${line} ${word}`.length > limit) {
      lines.push(line);
      line = word;
      if (lines.length === maxLines) break;
    } else line = line ? `${line} ${word}` : word;
  }
  if (line && lines.length < maxLines) lines.push(line);
  const shown = lines.join(' ');
  if (shown.length < text.trim().length && lines.length) lines[lines.length - 1] = `${lines[lines.length - 1].replace(/[.,;:]?$/, '')}…`;
  return lines;
}

function supportState(item: FishboneItem, evidence: any[]) {
  const linked = (item.evidence_ids ?? []).map((id) => evidence.find((record) => record.id === id)).filter(Boolean);
  if (linked.some((record) => record.nature === 'primary_record' && ['verified', 'fuzzy'].includes(record.quote_status))) return { fill: '#27846d', label: 'Linked to located primary-record evidence' };
  if (linked.length) return { fill: '#b97a21', label: 'Linked to a located quote or narrative item' };
  return { fill: '#8b92a0', label: 'No evidence item linked yet' };
}

export function FishboneSvg({ fishbone, problem, evidence, onSelect, onMore }: FishboneSvgProps) {
  const problemLines = wrap(problem || 'Event under investigation', 21, 5);
  return (
    <div className="fishbone-canvas-wrap">
      <svg className="fishbone-svg" viewBox="0 0 1200 520" role="group" aria-label="Six-M fishbone diagram. Select a factor to edit it in the list.">
        <line x1="40" y1="260" x2="965" y2="260" className="fishbone-spine" />
        <path d="M 940 241 L 978 260 L 940 279 Z" className="fishbone-spine" />
        <rect x="990" y="198" width="195" height="124" rx="10" className="fishbone-head" />
        <text x="1087" y="222" textAnchor="middle" className="fishbone-head-label">PROBLEM</text>
        {problemLines.map((line, index) => <text x="1087" y={246 + index * 17} textAnchor="middle" className="fishbone-problem" key={`${line}-${index}`}>{line}</text>)}
        {categories.map(({ name, x, side }) => {
          const items = fishbone[name] ?? [];
          const visible = items.slice(0, 4);
          const top = side === 'top';
          const lineX = top ? x - 96 : x + 96;
          const lineY = top ? 94 : 426;
          const labelX = top ? x - 176 : x - 176;
          const titleY = top ? 63 : 466;
          return <g key={name} className="fishbone-bone">
            <line x1={x} y1="260" x2={lineX} y2={lineY} />
            <text x={labelX} y={titleY} className="fishbone-category-label">{name.toUpperCase()}</text>
            {visible.map((item, index) => {
              const y = top ? 91 + index * 24 : 294 + index * 24;
              const textX = top ? x - 163 : x - 163;
              const status = supportState(item, evidence);
              const glyph = status.label.startsWith('Linked to located primary') ? '✓' : status.label.startsWith('Linked to') ? '!' : '?';
              const lines = wrap(item.text || 'Untitled factor', 28, 2);
              return <g
                key={item.id}
                role="button"
                tabIndex={0}
                aria-label={`${name} factor: ${item.text || 'Untitled factor'}. ${status.label}. Select to edit.`}
                className="fishbone-node"
                onClick={() => onSelect(item.id)}
                onKeyDown={(event) => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); onSelect(item.id); } }}
              >
                <title>{`${item.text || 'Untitled factor'} · ${status.label}`}</title>
                <circle cx={textX - 10} cy={y - 3} r="4" fill={status.fill} />
                <text x={textX - 10} y={y - 1} textAnchor="middle" className="fishbone-status-glyph">{glyph}</text>
                {lines.map((line, lineIndex) => <text x={textX} y={y + lineIndex * 12} className="fishbone-item-label" key={`${item.id}-${lineIndex}`}>{line}</text>)}
              </g>;
            })}
            {items.length > 4 && <g role="button" tabIndex={0} className="fishbone-more" onClick={() => onMore(name)} onKeyDown={(event) => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); onMore(name); } }}>
              <text x={labelX} y={top ? 192 : 398}>+{items.length - 4} more →</text>
            </g>}
          </g>;
        })}
      </svg>
      <div className="fishbone-legend"><span><i className="legend-primary">✓</i> Primary-record support</span><span><i className="legend-narrative">!</i> Located quote or narrative</span><span><i className="legend-missing">?</i> No evidence link</span></div>
    </div>
  );
}
