# PROGRESS.md

Log assumptions and decisions as you make them, not at the end. Newest entries on top.

## Assumptions log

- (2026-08-07) The first Groundline slice accepts UTF-8 labelled text rather than pretending mixed-format parsing is already complete. Unsupported claims are dropped, which is safer than guessing.
- (2026-08-07) A character-span citation is sufficient for the synthetic text corpus. PDF page and paragraph locators are a required addition when PDF ingest is added.
- (2026-08-07) Target-script fit in the assigned localization build uses display-width units as a preflight signal, not an assertion of final rendering fit in a game font.

## Decisions log

- (2026-08-07) Used LangGraph for named workflow topology and a durable relational ledger for checkpoints, audit events and per-item approvals. A graph checkpoint alone would not give a reviewable approval history.
- (2026-08-07) Kept extraction deterministic and testable with no key. A future model adapter must return only cited candidates and will be rejected when the span is absent.
- (2026-08-07) The localization kit creates its safety-critical source table locally, then uses SuperDocs only for a narrow human-reviewed readiness pass. This prevents an edit model from silently changing game strings or protected tokens.
- (2026-08-09) Incremental updates use a new document batch within the same run. Only keys present in that batch are re-evaluated; a changed value creates a conflict proposal instead of overwriting a committed row.
- (2026-08-11) Adopted the installed official MCP SDK v2 API (`MCPServer`) after the old FastMCP import path failed. The four required tools are now registered and an end-to-end MCP run completes.
- (2026-08-11) Tightened Compose database health checks after pgvector accepted connections before the target database was queryable. API startup now waits for a successful SQL query, not just an open socket.
- (2026-08-11) Added pgvector source retrieval with deterministic token-hash embeddings. This is a transparent offline fallback, not a claim of semantic retrieval; the provider boundary is ready for a model-backed replacement.
- (2026-08-12) Extended the review desk with source-file upload, cited source search and file-based incremental updates. The update control remains unavailable until a run is committed, preserving the human gate.
- (2026-08-12) Added watched-source polling for committed runs. Duplicate detection uses the exact normalized source-content hash already stored in the ledger, and a newly found file enters the same approval-gated incremental path as an API update.
- (2026-08-13) Added an optional Groq extraction provider. Model output becomes a fact only after its evidence quote is found exactly in the source. Invalid candidates are discarded, outages fall back to the deterministic extractor, and extract events report token usage and estimated cost.

## Cut list (secondary requirements 6 to 10)

- [x] #6 one-command bootstrap: kept. `docker compose up --build` starts FastAPI with PostgreSQL and pgvector locally.
- [x] #7 real tests without a live key: kept. Nine tests cover stop/resume, concurrent runs, embedded instructions, file ingestion, and focused updates.
- [x] #8 prompt-injection resistance: kept. Embedded instruction patterns are source content and become reviewable security alerts.
- [x] #9 concurrency safety: kept for separate run state. SQLite WAL plus optimistic run-version updates and the concurrency test protect this slice.
- [x] #10 cost/time reporting: kept. Every stage writes duration and `cost_usd` to `run_events`; deterministic stages record zero cost.

## Bugs and rough edges hit while using SuperDocs

For Task 4 question 1. Collect these as you go, don't reconstruct from memory later.

- (2026-08-07) No live product bug tested yet. The code follows the documented double-parse approval-event and mandatory top-level approval field behavior; this remains to be verified with a real account run.

## Reasoning-tier log (Codex quota tracking)

- (2026-08-07, graph and approval semantics) High. Resumability, per-item gates, conflict escalation and prompt-injection handling are correctness-sensitive.
- (2026-08-07, endpoints, UI, tests and docs) Medium. Straightforward implementation and verification work.
