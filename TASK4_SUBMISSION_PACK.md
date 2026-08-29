# SuperDocs Round 2: late submission package

Prepared on 29 August 2026.

The form closed on 27 August 2026. This document is the review pack for a late email submission. It points to the finished repositories and records what was actually tested. It does not claim that a video or public deployment exists.

## Submission links

- Groundline private repository: https://github.com/d0k7/doctask-dheeraj-mishra
- Assigned build pull request: https://github.com/superdocsapp/superdocs-builds/pull/34
- Kitline folder in the pull request: `use-cases/d0k7/in-game-text-localization-kit`
- Buyer research: `TASK3_BUYER_RESEARCH.md` in the Groundline repository

Repository access is required for Groundline because it is deliberately private. `o-kadam` should have a fresh GitHub collaborator invitation before the email is sent.

## What I completed

### Task 1: Groundline

Groundline is a vendor-document review system built with FastAPI, LangGraph, PostgreSQL with pgvector, React and an MCP server. It accepts related source documents, records facts with exact source spans, detects contradictions, stops for itemized human approval, and commits only the approved register rows.

The important behaviour is visible in the application:

- Named LangGraph stages: ingest, classify, extract, conflict check, synthesis, rule check, findings, human gate and commit
- A real stop at the approval gate and resume from the same run
- One approval or rejection per proposal
- REST and MCP interfaces for the workflow
- Prompt-injection text treated as untrusted source content and raised as a security alert
- Source search with citations, focused update batches and watched-source updates
- Optional Groq extraction with exact-quote validation and an offline deterministic fallback

### Task 2: Kitline, the assigned In-Game Text Localization Kit

Kitline creates a handoff document for game localization. It includes string IDs, English source strings, returned translations, character limits, speaker and scene context, protected terms and style rules. It checks token loss, token invention, protected terms and display-width risk locally before sending the generated handoff to SuperDocs.

SuperDocs is used through a server-side proxy. The browser never receives the API key. The app starts an async review in `ask_every_time` mode, lets the producer approve each proposed edit, renders the reviewed HTML and exports the result as DOCX.

The current UI includes a guided producer workflow, sample templates and string-table search. A width-calculation bug found during manual testing was fixed: ASCII protected tokens now retain their normal width in CJK locales while CJK glyphs count as double-width.

### Task 3: buyer research

`TASK3_BUYER_RESEARCH.md` contains ten evidence-backed buyer hypotheses. Each names a real company and relevant person, separates public evidence from inferred workflow pain, and proposes one specific SuperDocs use case. No outreach was done.

## Architecture

```mermaid
flowchart LR
    A[Vendor source files] --> B[Groundline FastAPI ingest]
    B --> C[LangGraph workflow]
    C --> D[Grounded facts and citations]
    D --> E[Conflict and rules checks]
    E --> F[Itemized human approval]
    F --> G[(PostgreSQL and pgvector ledger)]
    G --> H[Committed register]

    I[Game string table] --> J[Kitline local checks]
    J --> K[Generated HTML with chunk IDs]
    K --> L[Local Express proxy]
    L --> M[SuperDocs async review]
    M --> N[Human decision and DOCX export]
```

## Verification I completed

| Area | Result |
| --- | --- |
| Groundline offline suite | 18 tests passed. The suite covers restart and resume, isolated concurrent runs, prompt-injection handling, configurable rules, uploads, focused updates and watched-source updates. |
| Groundline production build | React production build passed. |
| Groundline Docker stack | PostgreSQL with pgvector was healthy. API and UI containers started successfully. A synthetic run completed create, execute, itemized approval, resume, commit and source search against PostgreSQL. |
| Kitline local tests | 7 tests passed, including the CJK protected-token width regression test. |
| Kitline production build | TypeScript and Vite production build passed. |
| SuperDocs integration | A synthetic localization handoff completed a live async review through the server-side proxy. The review state rendered in Kitline and a DOCX export completed. |
| Exported document | `localization-kit.docx` was opened and structurally checked. It contained the translator context, string table, all three returned translations, protected terms and style sheet. |

## Honest limits

- Groundline accepts TXT, Markdown, CSV, JSON, HTML and text-extractable PDFs. It does not claim DOCX or image-only PDF ingestion.
- Groundline's offline retrieval uses deterministic token hashing. It is reproducible but not broad semantic retrieval.
- Kitline is a focused handoff tool, not a full translation-management system. CSV, XLIFF and Google Sheets imports are not implemented.
- Kitline's display-width check is a preflight signal, not real game-font or device rendering.
- The work is locally runnable. No public deployment, recording or demo video is included in this late package.

## Copy for a late-submission email

Use the exact draft in `LATE_SUBMISSION_EMAIL.md`. Keep the email short, ask whether the closed form can still be reopened or whether this email package can be accepted, and include the two repository links.
