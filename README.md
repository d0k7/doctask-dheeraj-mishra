# Groundline

Groundline turns a small pile of related vendor documents into a cited register, pauses for itemized human approval, and commits only the approved register rows. It is deliberately built around the failure modes that make document automation dangerous: untraceable claims, silent conflict resolution, lost work after a crash, and prompt instructions smuggled in as source content.

## What works today

- A real LangGraph StateGraph drives named `ingest -> classify -> extract -> conflict_check -> synthesize -> rules_check -> findings -> human_gate -> commit` stages. It routes unknown sources to a documented skip decision, routes unsupported extraction to human review, and skips unchanged consistency rules on incremental updates.
- Every stage decision is logged to `run_events` with duration and cost fields.
- The durable run ledger persists source documents, facts with exact character spans, proposals, approvals and register-row hashes. Restarting the same `run_id` resumes from the next unfinished stage.
- A human or a script can approve and reject proposals independently. A rejected finding does not discard approved register rows.
- FastAPI and MCP expose matching ingest, review, approval and export actions.
- Embedded source instructions are detected and raised as `security_alert` proposals. They are never read as system instructions.
- `POST /runs/{run_id}/updates` creates a focused update batch. Only keys extracted from its new source are reconsidered; unchanged register-row hashes remain byte-identical, while contradictions become proposals for a human.
- `GET /runs/{run_id}/search?query=...` retrieves cited source documents. PostgreSQL uses pgvector cosine distance; SQLite uses the same deterministic vector calculation for offline tests.
- When `GROQ_API_KEY` is configured, Groq adds fact extraction from unstructured vendor text. Every proposed fact must contain an exact quote found in its source before it enters the ledger. Invalid model candidates are dropped, and provider errors fall back to the offline labelled-fact extractor.
- The React review desk accepts supported source-file uploads, surfaces the event trail and each approval decision, searches cited source material, and runs file-based incremental updates only after a committed run.
- A committed run can watch a local source folder for new files. Each unseen document starts one focused update batch, then pauses again for human approval before any register change is committed.
- Eighteen offline tests prove real process restart and resume, concurrent isolation, prompt-injection handling, configurable rules, upload ingestion, watched-source updates, and focused update behavior without a live model key.

The accepted input formats in this first slice are UTF-8 TXT, Markdown, CSV, JSON, HTML and text-extractable PDF documents. The extractor is deliberately conservative: only labelled facts become register rows, and every row has a source document plus a start and end character span. Unsupported prose is omitted rather than invented. DOCX and image-only PDF ingestion are intentionally not claimed.

## Run locally

The complete local stack is one command when Docker is available:

```powershell
docker compose up --build
```

This starts PostgreSQL with pgvector, the FastAPI service at `http://localhost:8000`, and the React review desk at `http://localhost:5173`.

For a lightweight test-only run without Docker:

```powershell
cd C:\Users\dheer\Downloads\groundline
.\.venv\Scripts\python.exe -m pip install -e .
$env:PYTHONPATH = "backend"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload
```

Create a run with `POST /runs` or upload source files through `POST /ingest/files`, start it through `POST /runs/{run_id}/execute`, inspect proposals at `GET /runs/{run_id}`, submit every per-item decision to `POST /runs/{run_id}/approvals`, then call `POST /runs/{run_id}/resume` to commit only approved register updates. A run can include declarative `rules` with `consistent` or `required` modes, so a new playbook rule is input data rather than a code change. Send new related sources to `POST /runs/{run_id}/updates` after a committed run. For watched updates, enable a committed run with `POST /runs/{run_id}/watch`, then place a supported file in `data/inbox/`. Docker mounts that folder at `/inbox`; `GROUNDLINE_WATCH_DIR` and `GROUNDLINE_WATCH_INTERVAL_SECONDS` configure another location or polling interval. The MCP surface is available with `$env:PYTHONPATH="backend"; .\.venv\Scripts\python.exe -m app.mcp.server`.

Run the verification suite:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## Architecture calls

The graph is LangGraph because its topology is visible and executable, while the relational run ledger owns resumability and review semantics. A graph-only checkpoint can restore computation but is not a sufficient audit record for approvals or immutable output hashes. SQLite is the zero-config test adapter; Docker Compose runs the same store against PostgreSQL with pgvector. Source embeddings are populated and searched now. The built-in provider is deterministic token hashing, which makes retrieval repeatable and free but lexical rather than semantic. A future model embedding provider can replace it without changing the store or API contract.

Groundline runs without a model key for offline tests. With `GROQ_API_KEY`, it uses `llama-3.3-70b-versatile` by default for wider text extraction while keeping citation validation and the human gate. The extract event records provider, token usage, and estimated provider cost. Groq is an extraction provider, not an embedding provider, so the deterministic pgvector-compatible retrieval remains the reproducible fallback.

## Synthetic scenarios

`data/synthetic/` includes a clean matching contract and invoice, an amendment that disagrees with the invoice, and a document with an attempted prompt injection. All are fabricated.

## Separate assigned SuperDocs build

The public pull-request-ready implementation lives at `superdocs-builds/use-cases/d0k7/in-game-text-localization-kit`. It creates localization kits, validates returned translations locally, then uses the documented SuperDocs document handoff, review, approval and export workflow.
