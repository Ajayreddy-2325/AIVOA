import { useEffect, useState } from 'react';
import { Badge, Button, Text, Textarea } from '@mantine/core';
import { useDispatch, useSelector } from 'react-redux';
import type { AppDispatch, RootState } from '../../app/store';
import { fetchSample, startAnalysis } from '../../api/client';
import { beginRun, resumeStream, STEPS } from './aiRunSlice';
import { resetInvestigation, setRunId } from '../investigation/investigationSlice';
import { RefinementPanel } from './RefinementPanel';

type InputMode = 'file' | 'text' | 'email';

export function AiPanel() {
  const dispatch = useDispatch<AppDispatch>();
  const run = useSelector((state: RootState) => state.aiRun);
  const actorName = useSelector((state: RootState) => state.session.actorName);
  const actorRole = useSelector((state: RootState) => state.session.actorRole);
  const actor = { actorName, actorRole };
  const [mode, setMode] = useState<InputMode>('text');
  const [text, setText] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [sample, setSample] = useState('');
  const [busy, setBusy] = useState(false);
  const [inputError, setInputError] = useState<string | null>(null);
  const [samples, setSamples] = useState<string[]>([]);
  const [samplesUnavailable, setSamplesUnavailable] = useState(false);

  useEffect(() => {
    fetch('/api/samples', { headers: { 'X-Actor-Name': actor.actorName, 'X-Actor-Role': actor.actorRole } }).then((response) => {
      if (!response.ok) throw new Error('sample list unavailable');
      return response.json();
    }).then((body) => { setSamples(body.samples ?? []); setSamplesUnavailable(false); }).catch(() => { setSamples([]); setSamplesUnavailable(true); });
  }, [actor.actorName, actor.actorRole]);

  const chooseMode = (next: InputMode) => {
    setMode(next);
    setFile(null);
    setSample('');
    setInputError(null);
  };

  const loadSample = async (filename: string) => {
    if (!filename) return;
    try {
      const loaded = await fetchSample(filename, actor);
      setFile(loaded);
      setSample(filename);
      setMode('file');
      setInputError(null);
    } catch (error) {
      setInputError(error instanceof Error ? error.message : 'Could not load the sample.');
    }
  };

  const analyze = async (keepPartial: boolean = false) => {
    if (!file && !text.trim()) {
      setInputError('Choose a source file or paste source text first.');
      return;
    }
    setBusy(true);
    setInputError(null);
    try {
      const result = await startAnalysis(file ?? text, mode === 'email' ? 'email' : 'text', actor);
      if (!keepPartial) dispatch(resetInvestigation());
      dispatch(setRunId(result.run_id));
      dispatch(beginRun(result.run_id));
    } catch (error) {
      setInputError(error instanceof Error ? error.message : 'The analysis could not be started.');
    } finally {
      setBusy(false);
    }
  };

  const currentNode = run.activeNode;
  const buttonLabel = busy ? 'Starting…' : run.status === 'running' ? 'Analysis in progress' : 'Analyze with AI';
  return (
    <aside className="copilot-panel" aria-label="AI copilot">
      <div className="copilot-heading">
        <div className="ai-star" aria-hidden="true">✳</div>
        <div><Text fw={700} size="sm">AI copilot</Text><Text size="xs" c="dimmed">Source-grounded suggestions</Text></div>
        <Badge color={run.status === 'failed' ? 'red' : run.status === 'completed' ? 'teal' : 'violet'} variant="light" ml="auto">{run.status === 'ready' ? 'Ready' : run.status.replace('_', ' ')}</Badge>
      </div>
      {run.demoReplay && <div className="demo-replay-banner" role="status"><b>DEMO REPLAY</b><span>This run used exact local cached model outputs. No Groq request was made.</span></div>}

      <div className="copilot-tabs" role="tablist" aria-label="Source input type">
        {(['file', 'text', 'email'] as const).map((item) => <button className={`tab ${mode === item ? 'active' : ''}`} type="button" key={item} role="tab" aria-selected={mode === item} onClick={() => chooseMode(item)}>{item === 'file' ? 'Upload file' : item === 'text' ? 'Paste text' : 'Paste email'}</button>)}
      </div>

      <div className="source-entry">
        <Text size="xs" c="dimmed">Use a source record to populate the review form. AI output is a suggestion.</Text>
        {mode === 'file' ? <div className="file-drop">
          <input type="file" accept=".pdf,.eml,.txt,application/pdf,text/plain,message/rfc822" aria-label="Upload PDF, email, or text file" onChange={(event) => { setFile(event.currentTarget.files?.[0] ?? null); setSample(''); }} />
          <span>{file ? file.name : 'Select a PDF, .eml, or .txt file'}</span>
          {sample && <small>Sample ready</small>}
        </div> : <Textarea minRows={8} maxRows={12} resize="vertical" value={text} onChange={(event) => setText(event.currentTarget.value)} placeholder={mode === 'email' ? 'Paste the email headers and body…' : 'Paste an incident report or investigation summary…'} aria-label={mode === 'email' ? 'Incident source email' : 'Incident source text'} />}
        <div className="panel-action-row">
          <label className="sample-select-label">Load sample
            <select value={sample} onChange={(event) => void loadSample(event.currentTarget.value)} aria-label="Load synthetic sample">
              <option value="">Choose…</option>
              {samples.map((item) => <option value={item} key={item}>{item.replaceAll('_', ' ').replace(/\.(pdf|eml|txt)$/i, '')}</option>)}
            </select>
          </label>
          <Button size="sm" onClick={() => void analyze()} disabled={busy || run.status === 'running'} loading={busy}>{buttonLabel} →</Button>
        </div>
        {samplesUnavailable && <Text size="xs" c="red">Sample list unavailable. You can still upload a file or paste source text.</Text>}
        {inputError && <div className="inline-error" role="alert">{inputError}</div>}
      </div>

      {run.status !== 'ready' && <div className="run-status" aria-live="polite">
        <Text size="xs" fw={700} c="dimmed" className="eyebrow">ANALYSIS STEPS</Text>
        {STEPS.map((step, index) => {
          const status = run.steps[step.id] ?? 'waiting';
          return <div className={`step-row ${status}`} key={step.id}>
            <span className={`step-dot ${status}`} aria-hidden="true">{status === 'complete' ? '✓' : status === 'failed' ? '!' : index + 1}</span>
            <Text size="xs" c={status === 'running' ? 'dark' : 'dimmed'}>{step.label}</Text>
            <span className="step-state">{status === 'running' && currentNode === step.id ? 'Working' : status}</span>
          </div>;
        })}
        {run.statusMessage && <div className="rate-status" role="status"><span className="spinner" aria-hidden="true" />{run.statusMessage}</div>}
        {run.messages.map((message) => <div className="run-message" key={message}>{message}</div>)}
        {run.status === 'connection_lost' && <Button size="xs" variant="light" mt="sm" onClick={() => dispatch(resumeStream())}>Resume stream</Button>}
        {run.lastError && <div className="run-error" role="alert"><b>Analysis stopped</b><span>{run.lastError}</span>{run.status === 'failed' && <Button size="xs" variant="light" color="red" disabled={busy || (!file && !text.trim())} onClick={() => void analyze(true)}>Retry and keep partial results</Button>}</div>}
      </div>}

      <RefinementPanel />

      <div className="ai-principle"><Text size="xs" fw={600}>Evidence before conclusions</Text><Text size="xs" c="dimmed" mt={4}>A located quote is not proof of a cause. Primary records and narrative statements stay distinct.</Text></div>
      <div className="copilot-footer"><Text size="xs" c="dimmed">AI suggestions never confirm a cause or save the investigation.</Text></div>
    </aside>
  );
}
