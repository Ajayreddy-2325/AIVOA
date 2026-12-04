import { useState, type ChangeEvent } from 'react';
import { Badge, Button, Popover, Text, TextInput, Textarea, Tooltip } from '@mantine/core';
import type { Provenance } from '../features/investigation/model';

type SourceLocation = { char_start?: number | null; char_end?: number | null; page?: number | null };

type Props = {
  label: string;
  value: unknown;
  provenance?: Provenance | null;
  aiValue?: unknown;
  onChange: (value: string) => void;
  onViewSource?: (location: SourceLocation) => void;
  multiline?: boolean;
  disabled?: boolean;
  placeholder?: string;
  inputType?: 'text' | 'date';
};

const displayValue = (value: unknown) => Array.isArray(value) ? value.join('\n') : value == null ? '' : String(value);

export function AIField({ label, value, provenance, aiValue, onChange, onViewSource, multiline, disabled, placeholder, inputType = 'text' }: Props) {
  const [opened, setOpened] = useState(false);
  const origin = provenance?.origin ?? 'none';
  const badge = origin === 'ai' ? 'AI-suggested' : origin === 'ai_edited' ? 'Edited' : origin === 'human' ? 'Entered by you' : 'No suggestion';
  const sourceSpan = provenance?.source_span;
  const status = provenance?.quote_status;
  const location = {
    char_start: provenance?.char_start,
    char_end: provenance?.char_end,
    page: provenance?.page,
  };
  const commonProps = {
    label,
    value: displayValue(value),
    onChange: (event: ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => onChange(event.currentTarget.value),
    disabled,
    placeholder,
    className: origin === 'ai' ? 'ai-suggested-field' : origin === 'ai_edited' ? 'ai-edited-field' : undefined,
  };

  return (
    <div className="ai-field">
      {multiline ? <Textarea {...commonProps} autosize minRows={2} maxRows={5} /> : <TextInput {...commonProps} type={inputType} />}
      <Popover opened={opened} onChange={setOpened} position="bottom-start" withArrow shadow="md" withinPortal>
        <Popover.Target>
          <Tooltip label={sourceSpan ? sourceSpan.slice(0, 140) : badge} openDelay={400}>
            <button className={`provenance-chip ${origin}`} type="button" aria-label={`${badge} provenance for ${label}`} aria-haspopup="dialog" onClick={() => setOpened((value) => !value)}>
              {origin === 'ai' ? '✳' : origin === 'ai_edited' ? '✎' : '•'} {badge}
            </button>
          </Tooltip>
        </Popover.Target>
        <Popover.Dropdown className="provenance-popover">
          <Text size="xs" fw={700}>{badge}</Text>
          {sourceSpan ? <Text size="xs" mt={6} className="quote-text">“{sourceSpan}”</Text> : <Text size="xs" c="dimmed" mt={6}>No exact source quote is attached to this suggestion.</Text>}
          {status && <Badge size="xs" mt={8} variant="light" color={status === 'verified' ? 'teal' : status === 'fuzzy' ? 'yellow' : 'red'}>{status} quote</Badge>}
          {origin === 'ai_edited' && (aiValue ?? provenance?.ai_value) != null && <Text size="xs" mt={8}><b>AI value:</b> {displayValue(aiValue ?? provenance?.ai_value)}</Text>}
          {onViewSource && typeof location.char_start === 'number' && typeof location.char_end === 'number' && (
            <Button size="compact-xs" variant="subtle" mt="xs" onClick={() => { onViewSource(location); setOpened(false); }}>View in source</Button>
          )}
        </Popover.Dropdown>
      </Popover>
    </div>
  );
}

export function ItemProvenance({ item }: { item: Record<string, any> }) {
  const origin = item.origin ?? 'human';
  const label = origin === 'ai' ? 'AI-suggested' : origin === 'ai_edited' ? 'Edited' : 'Entered by you';
  return <Badge className={`item-origin ${origin}`} size="xs" variant="light">{label}</Badge>;
}
