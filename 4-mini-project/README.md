# Server Log Incident Summarizer · AI-35

An on-call engineer can upload an application log, identify service-level error bursts and generate a downloadable incident report. The app opens with a synthetic dataset generated for this assignment.

## Demo




https://github.com/user-attachments/assets/7481a1eb-350d-439d-b775-8eea27126a31


<video src="media/app-demo.mp4" controls width="100%">
  Your browser does not support embedded video.
</video>

## Run locally

Use Python 3.11 or later from the project directory.

~~~sh
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
~~~

Copy .env.example to .env and enter your own Groq key locally to enable report generation. The dashboard and tests work without a key. Review the sample list before clicking Generate incident report.

## Input and design

data/server_logs.csv contains 360 synthetic records across auth, payments and search. Required fields are timestamp (UTC or offset-aware), service, level (INFO/WARN/ERROR), status_code (100–599), response_ms (nonnegative), and message. Naive times are interpreted as UTC. Invalid records halt analysis so totals can be reconciled.

Each product/service has its own dashboard section and independent UTC time range, selectable with a range slider or manual date/time entry at minute precision. Each section also has response-time and status-code range filters, with slider or manual numeric entry. The timeline is shared across service sections and has a multi-select so one or more services can be compared together; it uses each service's selected filters. The complete grouped-incidents table has its own service multi-select, and the report uses the incidents selected there. Text search and incident sorting apply consistently across the selected sections. Incident groups can be sorted by event count, time, product/service, response time, or message.

~~~mermaid
flowchart TD
  A[CSV] --> B[Validate and mask]
  B --> C[Count errors per service and quarter hour]
  B --> D[Group error signatures per service]
  C --> E[Timeline with spike markers]
  D --> F[Select up to 20 distinct examples]
  F --> G[Groq narrative]
  D --> H[Measured incident evidence]
  G --> I[Markdown report]
  H --> I
~~~

Streamlit handles upload, safe preview and download. pandas performs validation, filtering, grouping, totals and averages. Altair plots the timeline. Groq receives only JSON-encoded, redacted examples. No API call occurs until requested.

The brief leaves the spike threshold open. A window needs at least five errors and twice the previous quarter-hour count. A missing prior window counts as zero, including at the beginning of a file. Short uploads can therefore flag the first observed window. Grouping uses service and normalized message text with numeric IDs replaced. An incident row represents one signature over the uploaded interval. Distinct outages with identical messages may merge. This simple grouping is reproducible and does not need embeddings.

## System architecture and flow

The app separates Streamlit presentation and orchestration (`app.py`) from CSV validation, redaction, and incident analysis (`analysis_core.py`). The UI reads either an uploaded CSV or the included sample. The analysis layer validates the schema and records, masks recognizable sensitive values, then calculates the timeline and grouped errors. Those results power the dashboard without requiring an API key.

Report generation is an explicit, optional path. Only after the user clicks **Generate incident report** does the app select up to 20 distinct, redacted error-message samples and send them to Groq using `GROQ_API_KEY`. The full CSV is not sent. The response is checked for the required JSON fields, then combined with locally calculated incident evidence and made available as a Markdown download.

~~~mermaid
flowchart TD
  U[User] --> UI[Streamlit UI and orchestration<br/>app.py]
  UI --> SRC{Uploaded CSV or sample}
  SRC --> CORE[Validate, redact and analyze<br/>analysis_core.py]
  CORE --> DATA[Sanitized records, timeline and incident groups]
  DATA --> UI
  UI -->|Generate report clicked| SAMPLES[Select up to 20 distinct redacted messages]
  SAMPLES -->|GROQ_API_KEY| GROQ[Groq chat completion]
  GROQ --> PARSE[Validate response JSON]
  DATA --> REPORT[Combine model narrative with local evidence]
  PARSE --> REPORT
  REPORT --> STATE[Store report for current CSV]
  STATE --> DOWNLOAD[Download Markdown]
~~~

## AI workflow and responsible use

Configured Groq model: qwen/qwen3.8-27b. The app uses the Groq SDK and `GROQ_API_KEY`; it does not require an OpenAI API key. Override with GROQ_MODEL in the local environment if needed. prompts/v1.txt is the baseline and prompts/v2.txt is the active system prompt. The user prompt is a JSON array of at most 20 distinct masked messages selected from the most frequent groups, truncated to 300 characters each. The model returns a symptom summary, a hypothesis and an investigation step. The app validates all three fields and appends local service names, UTC intervals, counts and mean error latency. Only share synthetic or public non-confidential logs. Regex masking covers common emails, IPs and recognizable token forms and cannot identify every secret. The dashboard shows the number of replacements.

## Verification

Run `python test_project.py`. All 16 tests pass. See test-log.md for individual outcomes. The sample produces 19 errors, 20 masked values and a payments spike at 00:45 UTC on November 1, 2026 (10 errors, previous window 0). The app was smoke-tested locally, including successful report generation through Groq with the configured model.

Prompt change and re-test: v2 adds explicit instructions on evidence limits, uncertainty and treating log text as data. The same static prompt check found the explicit hypothesis instruction absent in v1 and present in v2. Its effect on actual model responses remains unmeasured.

## Deployment and submission

Live app URL: pending deployment. GitHub URL: pending publication. Publish the source to your GitHub account. In Streamlit Community Cloud select that repository and app.py. Set GROQ_API_KEY in app secrets. Open the sample, confirm the payments marker, generate a report and download it before adding the live URL here. history.bundle preserves the local development history; to recover it use git clone history.bundle incident-history.

## Three-hour build plan

Allow 25 minutes for schema and validation, 45 for aggregation and grouping, 30 for masking and prompt design, 35 for dashboard and report generation, 30 for tests, and 15 for deployment checks.
