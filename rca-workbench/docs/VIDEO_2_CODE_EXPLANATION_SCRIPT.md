# Video 2 — Code explanation script

**Company requirement:** 5–10 minutes. Aim for about 8 minutes.

This video is a tour of the code. You do not need to type code. Open each file, point at the part named below, and read the **SAY** text. Use **Command–P** in VS Code to find each file by its path.

## Before recording

1. Open the folder `/Users/ajayreddy/Desktop/AIVOA/rca-workbench` in VS Code.
2. Close the `.env` tab. Never show `.env`, an API key, or a terminal containing secrets.
3. Make VS Code text large enough to read. Press **Command–plus** once or twice if needed.
4. You can keep the website open in another window, but this video should mainly show the code.
5. Press **Shift–Command–5**, select the VS Code window, choose your microphone, and click **Record**.

## The video — open these files in order

### 0:00–0:35 — Start with the project map

**OPEN:** `README.md`

In VS Code, press **Command–P**, type `README.md`, and press **Return**.

**SAY:**

> “This project is an RCA Workbench for fictional pharmaceutical API incidents. The website uses React and Redux. The server uses Python and FastAPI. LangGraph connects the AI steps, Groq provides the model, and PostgreSQL saves investigations.”

### 0:35–1:20 — Show the main page

**OPEN:** `frontend/src/pages/WorkbenchPage.tsx`

Press **Command–P**, type the path, and press **Return**. Point to `sections` and the page layout where the Overview, Evidence, Investigation, Root causes and gaps, and Proposed CAPA sections are placed.

**SAY:**

> “This file lays out the workbench. It puts the investigation sections in the center, the section menu on the left, and the AI copilot on the right. The top buttons save a draft or send it for QA review.”

### 1:20–2:00 — Show how the user gives the AI a source

**OPEN:** `frontend/src/features/ai/AiPanel.tsx`

Point to the sample loader, file input, and `analyze` function.

**SAY:**

> “This is the AI copilot. A user can upload a PDF, paste text, or paste an email. The sample menu loads a fictional example. When the user clicks Analyze with AI, this component sends the source to the backend.”

### 2:00–2:35 — Show the API endpoint

**OPEN:** `backend/app/api/runs.py`

Point to the route that receives a run and reads the source input.

**SAY:**

> “This API route receives the source from the website. It creates an AI run and starts the analysis. The source file itself is not a finished RCA; it is the input for the workflow.”

### 2:35–3:05 — Show document reading

**OPEN:** `backend/app/ai/ingest.py`

Point to the code that handles PDF, email, or text and creates normalized text.

**SAY:**

> “This file reads PDF, email, and text input and turns it into normalized text. Later steps use that same text when they look for facts and source quotes.”

### 3:05–4:10 — Show the AI workflow

**OPEN:** `backend/app/ai/graph.py`, then `backend/app/ai/nodes.py`, then `backend/app/ai/llm.py`, then `backend/app/ai/prompts/extract.v1.md`.

Point to the graph connections, then show the functions for extracting facts, investigating, and proposing CAPA. In `llm.py`, point to `ChatGroq`, `with_structured_output`, and the JSON-mode fallback. In the prompt file, point to the rule to use only the source and leave unknown facts unknown.

**SAY:**

> “This graph connects the steps in order: read the source, extract facts, check evidence, build the investigation, propose CAPA, and validate the result. The LLM file calls Groq for structured suggestions. If a structured response is rejected, it can try JSON mode and validate the result in the app. The prompt says to use only the source and not invent missing facts. The suggestions still need human review.”

### 4:10–4:45 — Show evidence checks and guardrails

**OPEN:** `backend/app/ai/grounding.py`, then `backend/app/ai/guardrails.py`.

Point to the quote checks and validation rules.

**SAY:**

> “Grounding checks whether a quote can be found in the source. Guardrails check the investigation and CAPA relationships. A quote found in a report is not automatically proof from a primary record.”

### 4:45–5:30 — Show how results travel back to the page

**OPEN:** `backend/app/api/run_pipeline.py`, then `frontend/src/hooks/useRunStream.ts`.

Point to where the backend publishes updates and where the frontend listens for them.

**SAY:**

> “The backend sends progress and section updates while it works. The frontend listens to that stream, so the user can see the steps and the form fill in as results arrive.”

### 5:30–6:20 — Show how the form keeps human edits

**OPEN:** `frontend/src/features/investigation/investigationSlice.ts`, then `frontend/src/features/investigation/applyPatch.ts`, then `frontend/src/components/AIField.tsx`.

Point to the Redux state, patch merge, and provenance chip.

**SAY:**

> “Redux stores the investigation on the page. The patch code merges AI results into the form using stable IDs. The field component shows whether information is AI-suggested or edited by a person. This helps the user see what needs review.”

### 6:20–7:15 — Show saving and the audit trail

**OPEN:** `backend/app/api/investigations.py`, then `backend/app/models.py`, then `backend/app/api/audit.py`.

Point to the save route, database models, and audit functions.

**SAY:**

> “This API saves drafts and loads saved investigations. The database models store investigations, AI runs, and audit events. The audit code records saved changes and who made them.”

### 7:15–8:00 — Explain the boundary and finish

**OPEN:** `frontend/src/pages/WorkbenchPage.tsx` again, or return to the website.

**SAY:**

> “The role selector in this local demo is a demonstration control, not production sign-in. The AI does not approve a cause. The investigator reviews and submits the work, and QA handles its own review. That is the code path from an incident source to a saved, reviewable RCA.”

## Finish and save

1. Stop the recording.
2. Name it `RCA_Workbench_Code_Explanation.mp4`.
3. Watch it once. Make sure the code can be read and no `.env`, key, or private data appears.

## Keep the assignment private

The company brief says not to upload assignment materials or source code to GitHub or a public repository. Use the submission method in the company brief and make sure any video link is accessible to the evaluator only.
