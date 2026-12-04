# Video 1 — Live product demo script

**Company requirement:** 5–8 minutes. Aim for about 6½ minutes.

This is a follow-along script. Text under **DO** tells you what to click. Text under **SAY** is what you can read aloud. Use the fictional sample only.

## Before recording — do these steps with recording OFF

### 1. Make sure the app is open

- The website is at <http://localhost:5173>.
- Keep the database and website terminals running.
- If the API is already running, do not start another copy on port 8000.
- If the browser header is cut off, press **Command–minus** once or twice to zoom out.

### 2. Make this a live Groq run

The local model-response cache is on by default in `.env.example`. If you want this recording to make fresh Groq requests, do this before filming:

1. In VS Code, open `rca-workbench/.env` while screen recording is OFF.
2. Set `AI_CACHE_ENABLED=0` and `DEMO_REPLAY=0`. Do not change or show the API key.
3. Save `.env`, then close that tab so its contents cannot appear in the video.
4. Go to the terminal running the backend and press **Control–C** once to stop that backend.
5. In that same terminal, run these commands:

   ```sh
   cd /Users/ajayreddy/Desktop/AIVOA/rca-workbench
   unset GROQ_API_KEY DATABASE_URL AI_CACHE_ENABLED DEMO_REPLAY
   export SSL_CERT_FILE="$(.venv/bin/python -m certifi)"
   make backend
   ```

   Wait until the terminal says the API has started. Leave the website and database running. Do not show the terminal in the recording.

If you do not turn off the cache, this same sample may replay a saved model response instead of calling Groq. If you use a cached run, say so clearly in the video. Never claim a cached response was live.

### 3. Prepare the browser

1. Return to <http://localhost:5173>.
2. If an old investigation is open, click **Investigations** in the top bar, then click **New investigation**.
3. Confirm the page says **Draft investigation · Draft** and the AI-filled count is zero.
4. Confirm the AI copilot says **Ready**. If it shows **DEMO REPLAY**, this is not a live run.
5. Do one rehearsal with recording OFF. Live Groq can show a rate-limit countdown. If that appears, wait for it; do not click Analyze again.

### 4. Start the recording

1. Press **Shift–Command–5**.
2. Choose **Record Selected Portion** or **Record Entire Screen**.
3. Select the browser area. Click **Options**, then **Microphone**, then choose your microphone.
4. Click **Record**. Speak slowly. It is fine to pause while the AI works.

The spoken demo is about 6½ minutes. A live rate-limit wait adds time. If the finished video is longer than 8 minutes, trim only the quiet waiting time in a video editor; keep the click on Analyze and the completed result visible.

## The video — click and say these things in order

### 0:00–0:30 — Say hello and name the job

**DO:** Show the blank workbench and the AI copilot on the right.

**SAY:**

> “Hello. This is the RCA Workbench. RCA means Root Cause Analysis. I will give it a fictional incident report. The AI will suggest information for a human investigator to check. The AI does not make the final quality decision.”

### 0:30–1:10 — Pick the sample

**DO:** In the right-hand AI copilot, click the **Load sample** menu. Choose `incident crystallizer temp excursion`. Then point to the sample file name in the box.

**SAY:**

> “I am choosing the sample incident about a crystallizer temperature excursion. I have not filled in the RCA form by hand. The source document will provide the starting information.”

**DO:** Click **Analyze with AI →** once.

### 1:10–2:00 — Let the AI work

**DO:** Keep the right panel in view. Let the steps run. Do not click Analyze a second time.

**SAY:**

> “The app reads the source, extracts facts, checks the quotes, builds investigation suggestions, proposes CAPA actions, and checks the result. CAPA means Corrective and Preventive Action.”

If a line says **waiting for rate limit**, say:

> “The app is waiting for its allowed model time. It will continue by itself, so I am leaving it alone.”

Then wait. Do not press **Retry** unless the app says the analysis stopped. If it fails, stop the recording and fix the error before trying the video again.

Continue only when all six steps show **Complete**.

### 2:00–2:45 — Look at the Overview

**DO:** Click **Overview** in the left menu. Point to the incident details.

**SAY:**

> “The report describes deviation DEV-2026-041 at crystallizer R-301. It says the temperature indication reached 31 degrees Celsius for about 22 minutes. The app has put the reported details into the form so I can review them.”

### 2:45–3:35 — Check the source quote

**DO:** Click **Evidence** in the left menu. Find a quote with **View in source** and click it. Point at the highlighted words. Close the source viewer when done.

**SAY:**

> “I can open the source words behind a suggestion. ‘Verified quote’ means the words were found in the document. It does not mean the statement has been proven by a primary record. This report does not include the DCS trend, alarm audit trail, or TT-301 calibration certificate.”

### 3:35–4:35 — Look at the investigation and missing information

**DO:** Click **Investigation**. Show the 5 Whys and the fishbone picture. Then click **Root causes & gaps**. Point to one hypothesis and one gap.

**SAY:**

> “These are possible explanations for an investigator to consider. They are hypotheses, not confirmed causes. The missing-information list helps the team decide what records to collect before reaching a conclusion.”

### 4:35–5:30 — Look at the CAPA suggestions

**DO:** Click **Proposed CAPA**. Point to an action, its reason, its owner, and the effectiveness-check fields. Do not click the disabled export button.

**SAY:**

> “These are proposed actions for review. The investigator checks whether each action is useful and connected to a supported cause. The CAPA system handles the actual action and later effectiveness monitoring.”

**Important for the result currently on your screen:** it showed suggested due windows in January and February **2025**, even though the sample incident is dated **31 October 2026**. Point this out as something that needs review. Do not present those dates as accepted or correct. The actual Due date boxes were blank. Do not submit this investigation with those dates.

### 5:30–6:15 — Make one careful human edit

**DO:** Click **Overview**. Find the **Description** box. Add this note at the end:

`Investigator note: The report says the batch is on QA hold; verify the hold record.`

This note is based on the sample report. Do not add a fact that is not in the source. Point to the field’s **Edited** chip.

**SAY:**

> “I added a short investigator note and checked it against the source. The field now shows that a person edited it. The AI suggestion is still reviewable; a human remains responsible for the investigation.”

### 6:15–6:45 — Save and finish

**DO:** Click **Save** in the top bar. Wait for the saved message. Click **Investigations**, then open the row for the investigation you just saved. Show that the note is still there.

**SAY:**

> “I saved this as a draft and reopened it from the register. The investigator’s edit is still present. This finishes the product demo.”

Do **not** click **Submit for QA** for this sample. The sample is missing primary records, and a QA decision needs supporting evidence.

## If something goes wrong

- **Rate-limit countdown:** wait; do not click Analyze again.
- **Analysis stopped:** read the red message. Do not say the run worked. Take a screenshot and fix the error before recording again.
- **DEMO REPLAY banner:** stop and disclose that it is cached, or prepare a fresh live run using the steps above.
- **The sample menu is empty:** use **Upload file** and select `backend/samples/incident_crystallizer_temp_excursion.pdf`.
- **The form still looks faded:** the analysis has not completed. Wait for all six steps to say **Complete**.

## Save the video

Name it `RCA_Workbench_Product_Demo.mp4`. Watch it once. Check that the words and voice are clear and that no terminal, `.env`, API key, or unrelated personal information is visible.
