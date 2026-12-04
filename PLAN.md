# RCA Workbench — Assignment Understanding & Build Plan (v2, expert-reviewed)
AIVOA.AI · AI Product Engineer Challenge · 48 h deadline · revised 7 Nov 2026

Companion: `AGENT_PROMPT.md` (v2, self-contained; paste it to the building agent, then drive it phase by phase).

---

## 1. What the assignment asks
**Goal:** an AI-powered **Root Cause Analysis (RCA)** module for an **API manufacturer**, in the chain *Deviation → RCA → CAPA*.

**Must-haves (PDF §4):** input = PDF / pasted text / email · AI **extracts and populates the form via an AI panel** (not manual typing) · **5 Whys or fishbone** · **root causes + contributing factors** · **missing evidence** highlighted · **CAPA with short explanation** · user **reviews/edits before saving** · AI causes are **suggestions** until evidence-supported and confirmed by a qualified person.
**Stack (mandatory):** React + Redux · Python + FastAPI · LangGraph + Groq · PostgreSQL/MySQL.
**Traps:** don't build Complaint/Deviation/Change Control · **no GitHub of any kind (public or private)** · no UI template (design is evaluated) · you must explain/modify the code in the interview.
**Deliverables:** working app · Video 1 (demo, 5–8 min) · Video 2 (code walkthrough, 5–10 min) · submission form in the PDF.

## 2. Domain research (summary)
Sources: ICH Q7/Q9/Q10, industry SOP/CAPA guides (Rephine, Lachman, SG Systems, Pharma Manufacturing, PharmaSOP, BioProcess Intl).
- Flow: detect → QA → correction/containment → classification → impact → RCA (5 Whys, 6M, chronology) → verify against **primary records** → CAPA (owner, due date, effectiveness defined up front) → QA review → execution/VOE in the CAPA system.
- Regulators reject *unsupported* "human error"; shallow RCA, confusing correction vs corrective action, VOI-vs-VOE and vague effectiveness criteria are the classic failures.
- OOS results require Phase I (lab) before Phase II (manufacturing) investigation; RCA may legitimately conclude "most probable" or "not determined".

## 3. What the expert review changed (4 independent reviewers: GMP/QA, AI engineering, frontend/UX, evaluator/feasibility)
**Critical fixes now in the prompt**
1. **Groq models:** `llama-3.3-70b-versatile` and `llama-3.1-8b-instant` are deprecated for free/developer tiers (shutdown 16 Aug 2026) and `gemma2-9b-it` was shut down 8 Oct 2025 — I verified this on Groq's deprecations page. Default is now **`openai/gpt-oss-120b`** (dev: `gpt-oss-20b`), with a real 1-token model check. The PDF still names the old models but allows "any other reliable supported model" → recorded in DECISIONS.md; mention in Video 2.
2. **Rate limits:** Developer-plan limit for gpt-oss is **8K tokens/min, 200K/day** (free limits unpublished). A 3-call run exceeds 8K TPM, so the prompt adds a **token pacer**, small inputs for later nodes, and a visible "waiting for rate limit" step. *You check your own limits at hour 0.*
3. **"Found in source ≠ evidence":** evidence now has `located` (quote found) and `nature` (primary record vs narrative); a cause is `evidence_indicated` only with ≥1 located **primary-record** support. Otherwise it stays a hypothesis.
4. **Provenance by stable id, not array index**, with merge-by-id patches and tombstones (otherwise inserting/reordering rows corrupts "AI/Edited" marks).
5. **SSE correctness:** per-run event buffer with `Last-Event-ID` replay, client closes on completion, same-origin Vite proxy; graph runs once.
6. **Chat endpoint works before first save** (stateless, by `run_id`); **submit gate is no longer circular** (Investigator dispositions causes → Submit → QA confirms).
7. **OOS flow** (`lab_investigation_outcome`), `rca_conclusion` (confirmed / most probable / not determined), fixed sample numbers (batch vs jacket temperature; unspecified-impurity limit; methanol vs ICH Q3C), "human error" rule softened to a warning with systemic-link requirement.
8. **Confidentiality:** local zip only; never GitHub (even private).

**Scope cuts (explainability + 48 h):** e-signature, approve/return, optimistic locking, Alembic, 5-table schema (now 3 tables), multiple why-chains, reordering, editable fishbone SVG (edit via list), per-node model env vars, custom stream writer, LangGraph checkpointer.
**Judgment calls I made where reviewers disagreed (change them if you prefer):**
- Kept a minimal **audit table** (server-side, saves + cause transitions) despite the evaluator suggesting a cut — it is the clearest proof of "AI original vs human edit". Cut it first if time is short.
- Kept **QA-only Confirm/Rule out** (the assignment's "qualified person" rule) but dropped QA approval/e-sign.
- **Recurrence banner** is *stretch* (cheap, strong demo moment, but only after the golden path).
- Fishbone is a **read-only SVG** + editable list.

## 4. Product decisions (final)
| # | Decision | Why |
|---|---|---|
| 1 | Entity "RCA Investigation"; deviation = reference header; CAPA = "Proposed CAPA — handoff" (disabled export) | Unmistakable module boundary; say it in the first 20 s of Video 1 |
| 2 | Copilot panel on the right, auto-fill on first run; suggestion state lives in field chips (AI / Edited), not click-gates | Matches "AI populates the form"; fast demo |
| 3 | Chat refinements = diff card + Apply + Undo; human edits never overwritten | Safe human-in-the-loop |
| 4 | LangGraph: 3 LLM calls (extract → investigate → capa) + code nodes (ingest, ground_and_gap, validate) + one bounded repair loop | Coherent output, fits rate limits, great to explain |
| 5 | Strict `json_schema` structured output, separate LLM-facing models, one repair call, disk cache | Reliability |
| 6 | Quote grounding on a single **normalized text** (exact → fuzzy with numeric-token check → unverified) | Anti-hallucination; highlight offsets stay correct |
| 7 | Cause states: AI emits only hypothesis/evidence_indicated; only QA Reviewer confirms/rules out; confidence computed in code | Core assignment rule |
| 8 | Missing evidence tied to each hypothesis + rule-based checklist per deviation type (incl. OOS and drying) | Makes "missing evidence" visibly smart |
| 9 | DB: `investigations` (JSONB incl. CAPA + provenance), `ai_runs` (incl. source text), `audit_events` | Simple to explain |
| 10 | UI: 5 sections + outline rail + "Follow AI" auto-scroll, Mantine v7, record at 125% zoom | Whole fill is visible on video |

## 5. Timeline (budget ≈ 26 h build + 6 h video + 8 h sleep + buffer)
| Phase | Hours | Gate |
|---|---|---|
| **Hour 0 (you):** watch the video, check Groq limits, get key, start Docker | ≈1 | notes pasted into the prompt |
| P0 Scaffold | 2 | `make up`, health green, models respond |
| P1 AI core (CLI + eval on 3 samples) | 6 | tests pass, eval table sane |
| **P2 Streaming + form → GOLDEN PATH** | 7 | sample → live fill → edit → save → reload (by ~hour 17–20) |
| P3 Governance (dispositions, QA confirm, submit gate, audit, list) | 3 | |
| P4 Investigation UX (whys, fishbone, CAPA table, chat, recurrence) | 5 | |
| P5 Hardening, demo cache, docs | 3 | full E2E |
| Record Videos 1 & 2 (rehearse once, record Video 1 **live**) | 6 | |
| Sleep + buffer | rest | |
**Cut order:** recurrence → audit polish → chat-refine (only if the video isn't chat-driven) → list polish → fishbone SVG. **Never cut:** SSE auto-fill, provenance + quote, missing-evidence-per-cause, guardrail loop, save, QA-only confirm.

## 6. Wireframe (Workbench @1080p, 125% zoom)
```
┌ RCA Workbench · RCA-2026-0042 [Draft]  AI 47 · Edited 3 · Quotes 9/11   Acting as [Investigator▾]  Save  Submit ┐
├─────────────┬──────────────────────────────────────────────┬───────────────────────────────┐
│ OUTLINE     │ ⚠ Recurrence: RCA-2026-0011 (7 mo) – CAPA    │ AI COPILOT                    │
│ ● Overview  │   "retrain operators" may be ineffective     │ [Upload|Paste text|Paste email]│
│ ● Evidence  │ ── Overview ──────────────────────────────── │ ┌ drop zone / textarea ┐      │
│ ◐ Investig. │ Batch [ZV-2611 ▌AI] Equip [R-301 ▌AI]        │ [Load sample ▾] [Analyze ▸]   │
│ ○ Causes    │ Class: suggested MAJOR ▌AI  (QA decides)     │ ✓ Ingest ✓ Extract ✓ Check    │
│ ○ CAPA      │ ── Evidence ──────────────────────────────── │ ◐ Investigate ○ CAPA ○ Validate│
│ [Follow AI✓]│ BPR p.4 "38.2 °C…" ✓ verified [view]         │ › Overview: 14 fields         │
│             │ ░░ skeleton while Investigation runs ░░      │ › 3 missing evidence items    │
│             │                                              │ [Ask AI to refine…        ⏎]  │
└─────────────┴──────────────────────────────────────────────┴───────────────────────────────┘
```

## 7. Demo scripts
### Video 1 — product (target ≤ 7 min, recorded live)
1. (0:00) 20-s framing: "Deviation and CAPA are upstream/downstream systems; this module consumes a deviation reference and produces a reviewed root cause + proposed CAPA." Show the empty form: "I won't type; the AI panel does the work."
2. (0:30) **Wow moment:** Load sample (crystallizer) → Analyze. Stepper ticks; Overview outline dot pulses; view auto-scrolls; fields fade in with AI chips; panel logs "Overview: 14 fields". Evidence rows land with ✓/⚠/✗; click "view" → source drawer highlights the span.
3. (2:00) Investigation: the guardrail catches "operator error" from the report and a systemic why appears; 5 Whys + fishbone.
4. (3:00) Root causes: Hypothesis vs Evidence-indicated, computed confidence, **"to confirm you need…"**, Missing-evidence list; recurrence banner.
5. (4:00) CAPA: correction vs corrective vs preventive, rationale popover, structured effectiveness check.
6. (5:00) Edit a field (chip → "Edited"); chat "Make CAPA 2 more specific" → diff card → Apply (edited field kept); Save → reload.
7. (6:00) Switch to QA Reviewer → Confirm a cause (justification) → audit table (AI-original vs human); show Submit-gate blocker list.
8. (≤ 6:45) 30-s second input: paste the HPLC OOS email (shows Phase I `pending` ⇒ hypotheses only).
Mention once: no e-signature/approval — out of scope for this module.

### Video 2 — code (target ≈ 9 min)
Frontend (1.5): structure, `AIField`, `applyPatch` (by-id merge + provenance rule), `useRunStream`. API (1.5): `/docs`, runs + SSE replay, save, transition, submit. Extraction (1): `ingest` + normalization. LangGraph (3): `graph.py`, 3 LLM nodes + prompt file, `ground_and_gap`, `validate` loop; **run guardrail tests + CLI on camera**; mention the retired Groq models and gpt-oss choice, strict schemas, token pacer. AI→form (1): update → patch → SSE → reducer. DB (1): 3 tables, JSONB, audit diff.

## 8. Risk register
| Risk | Mitigation |
|---|---|
| Groq 429/slowness during recording | pacer + visible waiting state; dev on 20b; **record live**, replay cache only as disclosed fallback |
| Model deprecation surprises | real 1-token `check-models`; models via env |
| Invalid JSON | strict `json_schema`, separate LLM models, one repair call |
| Reads like a Deviation/CAPA/QMS module | naming, reference header, disabled export, no e-sign/approval |
| Hallucinated evidence | normalized-text grounding with numeric check; primary-record rule |
| Generic CAPA | rules G2–G4 + structured effectiveness |
| Over-large codebase | 3 tables, 5 sections, phase gates, ≤250 lines/file, WALKTHROUGH |
| Pattern differs from the video | owner video notes before P2; logic isolated in `applyPatch`/`useRunStream`/panel |
| Leaks | no git remote, `.env` ignored, never `cat .env`, rotate Groq key after submission, synthetic samples |
| Exhaustion | schedule includes 8 h sleep; golden path by hour ~20 |

## 9. Your to-do (owner)
1. **Hour 0:** watch the Drive video and note panel position, auto-fill vs button, highlight style, chat behaviour, missing-info prompts → paste into the "OWNER VIDEO NOTES" block of the prompt.
2. Check **https://console.groq.com/settings/limits**; create a key; put it in `backend/.env` (never share it). If TPM < 20K consider the paid Developer tier.
3. Start Docker (Postgres). Confirm Python ≥ 3.11 and Node ≥ 20.
4. Paste `AGENT_PROMPT.md` to the building agent and say **"start P0"**; review each phase status, then say **"go P1"**, etc.
5. Check the submission form for where videos should be hosted (don't use GitHub).
6. Interview prep: be able to explain (a) why 3 LLM calls, (b) provenance by id, (c) quote grounding, (d) located-vs-primary-record evidence rule, (e) cause state machine, (f) the validate loop — and live-modify one thing (e.g., add a guardrail).

## 10. Sources
- Rephine — investigations/CAPA & ICH Q7: https://www.rephine.com/resources/blog/understanding-investigations-root-causes-implementing-effective-capa-system
- Lachman — RCA in API manufacturing: https://www.lachmanconsultants.com/2026/06/root-cause-analysis-in-api-manufacturing-avoiding-recurring-deviations/
- IntuitionLabs — deviation/CAPA/change-control workflow: https://intuitionlabs.ai/articles/deviations-capa-change-control
- PharmaSOP — API deviation SOP: https://www.pharmasop.in/api-manufacturing-sop-for-handling-of-process-deviations-in-manufacturing-v-2-0/?amp=1
- BioProcess Intl — GMP deviations: https://bioprocessintl.com/qa-qc/biopharmaceutical-quality-managing-good-manufacturing-practice-deviations
- SG Systems — What is CAPA: https://sgsystemsglobal.com/guides/what-is-capa/
- Pharma Manufacturing — CAPA: https://www.pharmamanufacturing.com/home/article/55089775/ensuring-capa-lives-up-to-its-name
- Groq deprecations: https://console.groq.com/docs/deprecations.md · Groq rate limits: https://console.groq.com/docs/rate-limits.md · Groq structured outputs: https://console.groq.com/docs/structured-outputs.md
- FDA/HHS ICH Q3C tables (methanol 3,000 ppm): https://www.hhs.gov/guidance/sites/default/files/hhs-guidance-documents/FDA/24587685fnl_ICH-Q3C_Tables-and-List-Rev-4.pdf

**Not verified (flagged by reviewers; treat as fictional/plausible only):** ICH Q3A impurity thresholds, ICH Q7 section numbers, Part 11 clause numbers, Groq free-tier limits, latest package versions.
