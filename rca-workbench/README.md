# RCA Workbench

An AI-assisted Root Cause Analysis workspace for synthetic API manufacturing investigations. It streams the LangGraph analysis into a five-section review form, keeps AI provenance with each suggestion, and saves drafts to PostgreSQL.

## Start the scaffold

Requirements: Python 3.11 or newer, Node.js 20 or newer, npm, and Docker Compose.

```sh
cd rca-workbench
make install
cp .env.example .env
make up
```

Set `GROQ_API_KEY` in `.env` before checking model access. Do not commit `.env`.

In separate terminals, start the API and web app:

```sh
make backend
make frontend
```

Run the API as one worker: active run channels and RCA number generation are process-local.

The workbench shell is at <http://localhost:5173>. The API docs are at <http://localhost:8000/docs>. Check database liveness with `make health` and model access with `make check-models`.

The database starts with local-only development credentials defined in `docker-compose.yml`. Do not reuse them outside local development.

## P1 AI pipeline

The LangGraph pipeline reads PDF, `.eml`, and text input, normalizes the source once, extracts facts, grounds quotes, builds checklist gaps, proposes a five-Whys analysis and CAPA, then runs G1–G6 validation with one bounded retry. The source remains narrative unless it is itself recognized as a primary-record document. AI schemas cannot return cause status or confidence; code computes both.

Offline tests use a stub LLM and never call Groq:

```sh
make test
make frontend-test
make frontend-build
```

The live sample evaluation and single-file CLI require `GROQ_API_KEY` in `.env`:

```sh
make check-models
make eval
PYTHONPATH=backend .venv/bin/python -m app.ai.cli backend/samples/incident_crystallizer_temp_excursion.pdf
```

The samples under `backend/samples/` use fictional people, company, product, equipment, and batch data. The live evaluation uses Groq quota. To prime `.cache/llm/` with these samples while live access is available, run `make demo-cache`. The cache is local-only and gitignored. Set `DEMO_REPLAY=1` to require an exact cached prompt match and replay without calling Groq; the CLI and evaluation table identify replay mode, and a cache miss gives a specific error. A prompt, schema, model, or input change requires re-priming the cache.

`GROQ_TPM` defaults to 8,000 tokens/minute. The token pacer estimates prompt plus completion tokens, reads Groq rate-limit headers, and reports waits to the CLI. `GROQ_USE_DEV_MODEL=1` selects the configured 20B prompt-iteration model.

## Current scope

- FastAPI `/api/health` checks PostgreSQL only. It never calls Groq.
- SQLAlchemy creates the three initial PostgreSQL tables at API startup.
- Vite proxies `/api` to FastAPI; Redux Toolkit and Mantine are wired into the React shell.
- Groq model access is checked with one-token completions for both configured model IDs.

The P2 workbench accepts a PDF, `.eml`, `.txt`, pasted email, or pasted text. Runs stream updates over SSE with replay support. The form shows grounded source spans, evidence nature, a five-Whys chain, 6M factors, causes, gaps, and proposed CAPA. AI patches merge by stable item ID and preserve human edits. Saving a draft creates an RCA number and reloads the saved record. Sample selection loads one of the synthetic golden-path documents.

P3 adds Investigator cause dispositions, an RCA conclusion, a submission gate with clickable blockers, QA-only Confirm/Rule out actions, the investigations register, and a server-generated audit history. Submission requires a cause disposition, corrective/preventive CAPA owner and due date, a complete effectiveness check, a conclusion and justification, and interim controls for a most-probable or not-determined conclusion. QA confirmation also requires located primary-record evidence. The Acting as switcher is a local demo control, not authentication.

The graph's live run requires the local Groq key described above. Saving and governance actions require PostgreSQL (`make up`).

## P4 investigation UX

The Investigation section now supports inserting and deleting Why steps, linking evidence by stable ID, systemic-cause linting, and promoting a final Why or fishbone factor into a cause hypothesis. The 6M fishbone diagram is read-only and stays in sync with its editable category list. Proposed CAPA actions are shown in an editable handoff table.

After an analysis run, chat refinement proposes a field-level diff. Review and select each change before applying it; fields changed since the proposal are skipped, and an Undo toast is available for 10 seconds. Refinement uses the configured Groq model and the same local key as analysis.

To show the recurrence banner with the fictional historical RCAs, start PostgreSQL and run `make seed`. The seed command is idempotent. Recurrence lookup matches the same equipment or the same product and event type among submitted records from the past year.

If an analysis fails, already streamed form data remains visible and **Retry and keep partial results** runs the same source again. A lost SSE connection can be resumed. Rate-limit waits are shown in the AI panel. Empty, unsupported, oversized, and scanned-PDF inputs return a visible error; sample and register loading failures also show a recoverable message.

See [WALKTHROUGH.md](docs/WALKTHROUGH.md) for the Video 1 E2E checklist, Video 2 code map, and offline replay commands.

See [DECISIONS.md](docs/DECISIONS.md) for scaffold choices and [AGENT PROMPT.md](../AGENT%20PROMPT.md) for the phase-gated product requirements.
