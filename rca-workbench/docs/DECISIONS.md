# Decisions

## P0 scaffold

- The RCA product is created in `rca-workbench/`; the supplied plan and prompt stay at the workspace root.
- PostgreSQL 16 is the local database. SQLAlchemy uses PostgreSQL `JSONB`, and the API creates the schema on startup with `create_all` (no migration framework).
- The local `.env` is ignored. The checked-in `.env.example` contains no credential; the compose password is a local development value only.
- The Groq model defaults follow the supplied prompt: `openai/gpt-oss-120b` and `openai/gpt-oss-20b`. Groq's live model docs list both IDs, and its deprecation page says the former Llama defaults were shut down on 16 August 2026.
- The reference customer-complaint demo video has not been watched and no owner notes were supplied. For P2, follow the supplied §6 pattern: left outline rail, central five-section form, sticky right AI panel, auto-fill after Analyze, violet AI field chips, source quote popover, and a short thread of progress messages.
- CAPA execution and effectiveness tracking will remain with the external CAPA system. E-signature and QA approval workflows remain out of scope.

## P1 AI core

- Pinned LangGraph 1.2.20, langchain-groq 1.1.3, RapidFuzz 3.14.6, pypdf 7.0.0, pytest 9.2.0, ReportLab 5.1.0, and Tenacity 9.2.1 after checking package metadata. Installed `ChatGroq.with_structured_output` accepts `method`, `strict`, and `include_raw`; the installed LangGraph exposes `StateGraph` and async update streaming.
- Fact-extraction inputs are normalized to at most 11,000 characters so a 4,096-token completion can fit within the configured 8,000 TPM request budget. Investigation and CAPA nodes receive only compact facts, gaps, and verified evidence inventory; they never receive the full source.
- Quotes use exact matching first, then RapidFuzz partial alignment only for quotes at least 25 characters long, score ≥92, and matching numeric/unit tokens. Offsets refer only to normalized source text. Scanned PDFs fail with a clear message.
- A source quote alone cannot establish a cause. The server only accepts `primary_record` nature when the source itself begins as a recognized primary-record document; an incident report or email is treated as narrative even if the model labels its cited quote as primary.
- Groq calls use strict JSON Schema, one bounded repair call, local disk caching, a cache-only `DEMO_REPLAY` mode, and a Tenacity retry of at most three attempts for rate limits. The HTTP response hook records Groq token-limit headers for pacing.
- OOS manufacturing causes remain hypotheses until a located primary Phase I laboratory investigation record supplies an outcome. Retest/resampling CAPA proposals are removed while Phase I is pending.
- The sample-evaluation command is implemented but no live Groq evaluation was run in P1 because `GROQ_API_KEY` is not configured. Run `make check-models` and `make eval` after setting it in the local `.env`.
- All sample documents are synthetic. Unit tests inject a fake structured model and do not call Groq.

## P2 streaming and form

- The run graph executes once in a background task. An in-memory channel retains numbered SSE events and serves `Last-Event-ID` replay; completed event snapshots are stored on the corresponding `ai_runs` row so a finished run can be replayed after an API restart.
- Each completed graph node emits section patches. The Redux `applyPatch` path merges array items by stable ID, preserves human and edited items, and honors deleted-item tombstones. Scalar provenance stays keyed by field path.
- Source files and pasted email/text use the same run endpoint. The sample selector serves only the three synthetic golden-path documents.
- P2 saves an RCA draft and reloads it from PostgreSQL. Audit diffs, cause transitions, Submit gating, and QA governance remain in P3.
- The draft create/update/reload path and run SSE/document retrieval passed against a disposable local PostgreSQL instance. The live AI run remains unverified because `GROQ_API_KEY` is not configured.

## P3 governance

- Investigator dispositions are stored on cause items as `{value: pursue|dismissed, reason}`; a dismissal requires a reason. Submission saves the latest draft first, then applies a server-side gate and returns field-addressable blockers.
- Corrective and preventive CAPA proposals need an owner role, explicit due date, and all six effectiveness-check fields before submission. The AI due window remains a suggestion until the Investigator enters a due date.
- QA cause transitions are accepted only after submission and only with the `QA Reviewer` actor role. Confirmation also checks for a located, supporting primary-record evidence link; every transition requires a justification.
- Saves, submit, and QA transitions write server-generated append-only audit events. Array changes use stable item IDs and attribute AI-originated values separately from human edits.
- The actor name/role switcher is a local demo control, not authentication or real RBAC. QA and submit restrictions are enforced at the API boundary using its request headers, consistent with the supplied no-auth scope.
- Submission, QA transition, and audit routes passed end-to-end against a disposable local PostgreSQL instance; unit tests cover gate blockers and audit attribution.

## P4 investigation UX

- The reference video notes remained blank, so the supplied §6 chat pattern applies: chat produces a reviewable diff card with selected changes, Apply, skipped stale fields, and a snapshot Undo for 10 seconds.
- Refinement is stateless by `run_id` and accepts only a completed run plus the current analysis. The server exposes only untouched AI-owned text fields to the model; stable IDs and old values are returned with each proposed change. Applying a proposal marks the item as human-reviewed, so later AI patches preserve it.
- The Why editor can insert/delete steps and attach evidence IDs. Unsupported terminal people-blaming answers show a lint prompt; they remain editable for the investigator to resolve. Promoting a Why or fishbone factor creates a human cause hypothesis that still follows P3 governance.
- The fishbone is a read-only SVG paired with the category-grouped editable list, following the requested 6M mapping and evidence status cues. CAPA is a table with correction/corrective/preventive guidance, linked causes, owner, due date, effectiveness check, and light proposal status.
- Recurrence is a read-only lookup over submitted records from the last 12 months, matching equipment or product plus event type. `make seed` idempotently adds three fictional historical RCAs, including the R-301 retraining-only CAPA used by the sample 1 banner.
- The AI counter counts visible AI-filled and edited fields; quote counts include verified and fuzzy-located quotes. Live chat refinement was not verified because `GROQ_API_KEY` is not configured.

## P5 hardening

- A failed analysis keeps streamed form patches. **Retry and keep partial results** submits the same source as a new run and lets the stable-ID `applyPatch` merge preserve human edits. A 429 retry wait is shown in the step panel, and a dropped stream can still be resumed.
- Demo cache generation is explicit (`make demo-cache`) and uses live Groq access for the three synthetic samples. `DEMO_REPLAY=1` remains cache-only and requires an exact model/schema/prompt/input match; CLI and eval disclose when replaying. Cache files remain under the ignored `.cache/llm/` path and are never committed.
- AI array IDs are deterministic from the normalized source fingerprint and item kind/index. The IDs remain stable across repeated analysis of the same input, so exact cached prompts that include evidence/cause IDs remain replayable. Human IDs remain client-generated.
- Empty input, unsupported/scanned files, run failures, sample-list failures, and an empty investigation register have visible messages. No fallback invents analysis when the replay cache misses.
- `docs/WALKTHROUGH.md` maps the product E2E checklist and code walkthrough to the current implementation. The product demo should be live; cached replay must be disclosed if used.
- AI coding tool used: Codex in the local IDE. No git remote was configured, and no repository push was performed.
- Verification completed here: 52 backend tests, Python `compileall`, 8 frontend tests, TypeScript/Vite production build, and a PostgreSQL API E2E using the offline stub LLM through SSE, save, submit, QA, audit, and list. After a key was configured, one-token completions for both configured Groq models passed.
- The model checker now uses HTTPX, matching the app's Groq transport. Its previous `urllib` requests received a plain-text Cloudflare `1010` block in this environment; the HTTPX checks succeeded. A shell-level `GROQ_API_KEY` takes precedence over `.env`, so clear an inherited variable when testing the file value.
- A live sample evaluation and demo-cache generation have not been run with the configured key. Earlier, before a key was available, `make demo-cache` failed with setup instructions and `DEMO_REPLAY=1 make eval` reported exact-cache misses for all three samples without calling Groq. The exact-cache unit test verifies replay without a live call. Docker is unavailable and `ruff` is not installed here.
- To finish live sample verification: run `env -u GROQ_API_KEY make demo-cache`, then `env -u GROQ_API_KEY DEMO_REPLAY=1 make eval`. For the Docker-backed UI run, start with `make up`, `make seed`, `make backend`, and `make frontend`.
