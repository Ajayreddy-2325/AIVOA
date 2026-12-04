# RCA Workbench walkthrough

This guide follows the two short recordings in the assignment: first a product demonstration, then a code tour. Use synthetic samples only. The `Acting as` control is a demo role selector, not authentication.

For read-aloud instructions, see [Video 1 — Live product demo script](VIDEO_1_LIVE_PRODUCT_DEMO.md) and [Video 2 — Code explanation script](VIDEO_2_CODE_EXPLANATION_SCRIPT.md).

## Before recording

1. Start PostgreSQL with `make up`; start the API with `make backend` and the UI with `make frontend` in separate terminals.
2. Put a Groq key in the ignored local `.env`, then run `make check-models`. Never show the key in a recording or commit `.env`.
3. Run `make seed` once to add the three fictional historical investigations. The seed is idempotent; the R-301 entry drives the crystallizer recurrence banner.
4. For the live product recording, leave `DEMO_REPLAY=0` and analyze the crystallizer sample through the UI. Use the cache only as a disclosed fallback: first run `make demo-cache` while live Groq access is available, then set `DEMO_REPLAY=1` and say that the AI results are cached.

## Video 1 — product demonstration checklist

1. Show the empty investigation form and the right-side AI copilot. Explain that the deviation is a QMS reference, RCA review ends at QA submission, and CAPA execution remains in its own system.
2. Load `incident_crystallizer_temp_excursion.pdf` and choose **Analyze with AI**. Let the stepper and section patches run. The form fills from the source; the recurrence banner should reference the seeded R-301 investigation.
3. Open an evidence quote in the source viewer. Point out the quote status and primary-record versus narrative distinction. Review the missing records tied to the hypotheses.
4. Review the single 5-Whys chain: edit a question, insert a step, attach evidence, and use the system-level lint or promote the final Why into a cause. Review the read-only 6M SVG and edit a factor in its category list.
5. Review CAPA type, rationale, linked cause, owner, due date, structured effectiveness check, and light proposal status. Show the disabled export explanation.
6. Ask the copilot to make a CAPA more specific. Review the field-level diff, uncheck a change, apply the rest, and use the 10-second Undo. If a field changed while the proposal was running, show that it is skipped.
7. Edit a field and confirm its chip says **Edited**. Save, open the investigation register, reload the RCA, and confirm the value and provenance persist.
8. Submit as Investigator. Resolve one blocker if needed, then switch to QA Reviewer and confirm or rule out a cause with justification. Show the audit history. No e-signature or QA approval action exists in this module.
9. Optional second input: load `email_hplc_impurity_oos.eml` and show Phase I pending, hypotheses only, and no retest CAPA.

## Video 2 — code walkthrough map

### 1. Frontend structure and form interaction

- `frontend/src/app/App.tsx` switches between the RCA Workbench and investigation register.
- `frontend/src/pages/WorkbenchPage.tsx` lays out the outline rail, form sections, actor selector, submit flow, recurrence banner, and audit history.
- `frontend/src/features/investigation/` contains the five sections. `InvestigationSection.tsx` edits Why steps and 6M factors; `FishboneSvg.tsx` renders the read-only diagram; `CapaSection.tsx` renders the editable handoff table.
- `frontend/src/features/investigation/investigationSlice.ts` owns analysis data, edits, stable IDs, tombstones, and saved status. `applyPatch.ts` is the only merge path for streamed AI data and chat proposals.
- `frontend/src/components/AIField.tsx` shows provenance chips and source context. `SourceViewerDrawer.tsx` renders the normalized source around the located quote.

### 2. API and streaming

- `backend/app/main.py` creates the three SQLAlchemy tables and registers the API routers.
- `backend/app/api/runs.py` accepts PDF, `.eml`, `.txt`, or pasted text and exposes the numbered SSE stream and source viewer endpoints.
- `backend/app/api/run_channels.py` buffers SSE events for replay. `backend/app/api/run_pipeline.py` runs the graph once, publishes section patches, and stores snapshots for reconnects.
- `backend/app/api/investigations.py` saves drafts and creates server-side audit diffs. `governance.py` handles submission and QA-only cause transitions. `refine.py` returns stateless, field-level refinement proposals. `recurrence.py` reads submitted matches from the prior 12 months.

### 3. Source extraction and grounding

- `backend/app/ai/ingest.py` extracts PDF, email, and text content and normalizes it once. Offsets and the source viewer refer to this normalized text.
- `backend/app/ai/grounding.py` verifies exact or fuzzy quotes, checks numeric tokens, and records unverified quotes without treating them as evidence.
- `backend/app/ai/checklists.py` adds evidence gaps based on the deviation type.

### 4. LangGraph and guardrails

- `backend/app/ai/graph.py` wires ingest, extraction, grounding, investigation, CAPA, and validation nodes. `nodes.py` is where LLM proposals receive stable IDs and code-derived statuses.
- The versioned prompt files are in `backend/app/ai/prompts/`. `guardrails.py` checks systemic causes, cause links, corrective/preventive actions, primary evidence, and terminal human-error wording.
- Run the offline guardrail and injection tests with `make test`. `make eval` runs the three golden samples against Groq; it spends model quota. `DEMO_REPLAY=1 make eval` reports when it is using local cached model outputs.

### 5. AI-to-form path

The graph emits `patch` SSE events → `useRunStream.ts` parses and deduplicates them → Redux calls `applyPatch.ts` → sections render updated values and provenance. Merge-by-ID keeps edited items and honors deletion tombstones. Chat refinement uses the same merge path after the investigator selects fields in the diff card.

### 6. Database and audit

- `backend/app/models.py` defines `investigations`, `ai_runs`, and `audit_events`. The investigation analysis and per-item provenance use PostgreSQL JSONB.
- `backend/app/api/audit.py` compares saved JSON by stable item ID and attributes AI-originated values separately from human edits. Audit records are created on saves, submit, and QA transitions.
- `backend/app/seed.py` adds synthetic prior investigations for the register and recurrence banner; it does not add real-world data.

## Offline replay commands

Prime the cache once while live Groq access is available:

```sh
make demo-cache
```

Replay an exact cached input without a Groq request:

```sh
DEMO_REPLAY=1 PYTHONPATH=backend .venv/bin/python -m app.ai.cli backend/samples/incident_crystallizer_temp_excursion.pdf
DEMO_REPLAY=1 make eval
```

The cache is under `.cache/llm/`, which is gitignored. Replay requires an exact match for model, prompt version, schema, and input. A miss is shown explicitly; regenerate the cache with live Groq access after changing any of those inputs.
