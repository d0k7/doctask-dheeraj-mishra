# SuperDocs Round 2: submission pack

Prepared: 15 August 2026

This pack covers the completed work, architecture, demo recording and final response copy. It is deliberately precise about what was tested and what remains a local-demo limitation. The original task PDF is not currently present in the workspace, so this is written from the implemented requirements and should be adapted only if the submission form asks for a different field name or video duration.

## What I built

### Groundline: cited vendor-document review system

Groundline accepts related vendor documents, extracts only grounded labelled facts, detects conflicts, stops at a per-item human approval gate and commits only approved register rows. It exposes the same workflow through FastAPI and MCP.

The system is designed around the failure modes that make document automation dangerous: claims without provenance, silent conflict resolution, lost work after a crash and instructions hidden inside a source document.

### Kitline: In-Game Text Localization Kit

Kitline prepares a game-string table for translation vendors. It retains immutable source strings alongside target text and flags protected-token loss, token invention and display-width risk before a producer hands off strings. It uses SuperDocs for a narrow, human-reviewed translator-readiness pass and approved DOCX export.

Public pull request: [superdocsapp/superdocs-builds#34](https://github.com/superdocsapp/superdocs-builds/pull/34)

## Architecture

### Groundline

```mermaid
flowchart LR
    A[UTF-8 vendor documents] --> B[FastAPI ingest]
    B --> C[LangGraph stages]
    C --> D[Classify and extract]
    D --> E{Exact source quote found?}
    E -- no --> F[Discard unsupported candidate]
    E -- yes --> G[Conflict and rules checks]
    G --> H[Itemized human gate]
    H -- approve or reject each item --> I[Durable ledger]
    I --> J[Committed vendor register]

    C --> K[run_events: duration and cost]
    D --> L[Optional Groq extraction]
    L --> E
    L -- unavailable --> M[Deterministic extractor]
    M --> E

    N[MCP tools] --> C
    O[Watched local folder] --> P[Focused update batch]
    P --> G

    Q[(SQLite tests or PostgreSQL + pgvector)] <--> I
```

The graph provides visible execution stages. The relational ledger owns resumability, citation spans, proposal state, per-item approvals and immutable committed-row hashes. A graph checkpoint by itself is not an auditable approval record.

### Kitline and SuperDocs

```mermaid
flowchart LR
    A[Producer pastes JSON-like string table] --> B[Local deterministic validator]
    B --> C[Source, target, context and glossary review table]
    C --> D[Generated HTML with stable chunk IDs]
    D --> E[Local Express proxy]
    E --> F[SuperDocs async review]
    F --> G[Per-change human decision]
    G --> H[SuperDocs DOCX export]

    B --> I[Token, markup, newline and display-width findings]
    J[SUPERDOCS_API_KEY in local .env] --> E
```

The browser never receives the SuperDocs key. The proxy is the only process that sends authenticated SuperDocs requests. Kitline does not translate strings or auto-approve a proposed edit.

## Key engineering decisions

| Decision | Why it was chosen | Trade-off |
| --- | --- | --- |
| LangGraph plus a relational ledger | The stages remain visible while approvals and resumes have a durable audit trail. | More persistence code than a graph-only prototype. |
| Exact citation validation for Groq output | Model output is accepted only when the proposed evidence quote occurs exactly in the source. | Useful unlabelled facts can be dropped rather than guessed. |
| Offline deterministic extractor and embeddings | The core test suite works with no paid model key. | Retrieval is lexical, not broad semantic understanding. |
| Per-item approval gate | A reviewer can reject one conflict without discarding safe rows. | Requires an explicit decision for each proposal. |
| Local localization preflight | Token and markup integrity need a deterministic safety check, not an edit-model guess. | Display-width is a conservative proxy, not game-font pixel rendering. |
| Server-side SuperDocs proxy | Prevents exposing the API key to a browser or committing it. | The demo must run with a local Node server or equivalent deployed secret. |

## Evidence and verification

| Area | Evidence |
| --- | --- |
| Groundline workflow | Named LangGraph stages, durable run ledger, REST and MCP interfaces, injection alerts, focused updates and watched-source updates are implemented. |
| Groundline offline tests | On 15 August 2026, `./.venv/Scripts/python.exe -m pytest -q` passed 14 tests in 24.62 seconds. The suite covers kill and resume, run isolation, prompt injection, upload ingestion and focused updates without a live model key. |
| Kitline deterministic checks | On 15 August 2026, `npm test` passed all 3 tests covering the localization validation path. |
| Kitline production build | On 15 August 2026, `npm run build` completed successfully with TypeScript and Vite. |
| Live SuperDocs workflow | On 13 August 2026, a synthetic chunked localization kit completed async review, explicit approval and DOCX export with HTTP 200. The app proxy was also verified to pass generated chunked HTML and return an exported DOCX. |
| Buyer research | Ten evidence-backed buyer hypotheses are in [TASK3_BUYER_RESEARCH.md](TASK3_BUYER_RESEARCH.md). Each separates public facts from inferred workflow pain. |

## Honest limits

- Groundline currently accepts UTF-8 text documents. Production PDF, DOCX and OCR ingest needs page and paragraph citation locators before it should be represented as complete.
- Groundline’s built-in embeddings are deterministic token hashes. They are reproducible and pgvector-compatible, but they are not a semantic embedding model.
- Groq improves extraction when configured, but it is optional. The offline fallback remains deliberately conservative.
- Kitline accepts a configured JSON-like string model. It is not a full translation-management system and does not parse every vendor format.
- Kitline’s width warning is not a final render test in a game font, device or UI layout.
- A local live SuperDocs integration was verified. A shareable public deployment still requires a hosting account and deployment-time `SUPERDOCS_API_KEY` secret.

## Demo video script

Target duration: 5 to 6 minutes. Record the running applications only. Do not show `.env`, API keys, terminal history containing secrets or a private database.

### 0:00 to 0:25: problem and outcome

Say:

> I built two connected pieces of document workflow engineering. Groundline is a cited, approval-gated vendor-document system. Kitline is my assigned SuperDocs build for safe in-game localization handoff. Both keep a human in control of the high-risk decision.

Show the Groundline review desk and then the Kitline landing view.

### 0:25 to 2:35: Groundline critical path

1. Upload `clean-contract.txt`, `clean-invoice.txt` and `amendment.txt` from `data/synthetic/`.
2. Create and execute a run.
3. Show the visible event trail progressing through ingest, classify, extract, conflict check and human gate.
4. Open a proposal and show its exact source citation span.
5. Approve one safe row and reject or escalate a conflicting row.
6. Resume the run and show that only approved rows commit.
7. Briefly show the `adversarial-notes.txt` security alert to demonstrate that embedded instructions are treated as source content, not system commands.

Say:

> The important claim here is not that the system can summarize a contract. It is that it cannot silently commit an unsupported fact or overwrite a conflict without a person deciding.

### 2:35 to 4:50: Kitline and SuperDocs critical path

1. Open Kitline and show the synthetic sample table with context, limits and protected tokens.
2. Deliberately change a protected token or make a target string longer, then run validation.
3. Show the row-level token or width finding.
4. Restore the safe value.
5. Start the SuperDocs readiness pass. Show that the app sends generated, chunked HTML through its server proxy.
6. Show the returned review state, make an explicit per-change decision and export the final DOCX.

Say:

> SuperDocs is used for the human document-review and export workflow. The safety-critical localization checks run locally first, so the source strings and protected tokens cannot be silently rewritten by an editing model.

### 4:50 to 5:30: public contribution and honest boundaries

Show pull request #34, then state:

> The public contribution is submitted as an open pull request. I also documented ten evidence-based buyer hypotheses. This is a working vertical slice, not a claim that either product is feature-complete. The main next production steps are richer document ingest for Groundline and a deployed, secret-managed Kitline instance.

## Copy-ready final submission answers

### What did you build?

I built Kitline, an in-game text localization kit that turns a string table into a translator-ready review document. It preserves immutable source strings, context, limits and protected tokens, flags token and display-width risk locally, then uses SuperDocs for an explicit human-reviewed readiness pass and DOCX export. The public implementation is submitted in PR #34.

Alongside the assigned build, I built Groundline, a private cited document-review system. It uses visible workflow stages, exact source citations, per-item human approval, durable resume semantics and matching REST and MCP interfaces for vendor-document workflows.

### How did you use SuperDocs?

Kitline generates stable chunked HTML from the localization table and sends it through a server-side proxy to SuperDocs. It starts an async review in `ask_every_time` mode, presents proposed changes for explicit approval and exports the approved document as DOCX. The API key stays only in the local server environment. I verified the synthetic flow end to end on 13 August 2026: async review, explicit approval and DOCX export all completed successfully.

### What makes the build different from a generic AI document editor?

It is designed around a real localization failure mode. A wrong translation can be caught by a linguist, but a dropped `{playerName}`, broken `[ITEM_ID]`, changed markup tag or over-wide mobile UI string can still break the game. Kitline treats these as deterministic preflight checks and keeps the producer responsible for the final decision. SuperDocs provides the review and export workflow around that safety layer.

### What product bug or integration issue did you find?

I did not find a reproducible SuperDocs product bug, so I would not claim one. The integration work did surface two implementation requirements that are easy to miss: the authenticated API key must stay server-side, and the generated document HTML must be included in the async review request. I resolved these in the local proxy and verified the complete review and export flow. This is integration feedback, not a claim of a product defect.

### What would you build next?

For Kitline, I would add direct CSV, XLIFF and Google Sheets imports, terminology enforcement by locale and a real font or device rendering check. For Groundline, I would add PDF and DOCX ingestion with page-level citations, role-based review queues and a semantic embedding provider with the same citation gate.

## Final checklist

- [x] Groundline code, tests, architecture and honest limits are documented.
- [x] Kitline is built, tested, production-built and submitted as public PR #34.
- [x] Live SuperDocs review, explicit approval and DOCX export were verified with synthetic data.
- [x] Ten buyer hypotheses are evidence-backed and submission-ready.
- [x] Final offline verification on 15 August 2026: Groundline 14 passed, Kitline 3 passed, Kitline production build passed.
- [ ] Record and upload the demo video using the script above.
- [ ] Deploy Kitline with `SUPERDOCS_API_KEY` stored only as a hosting-provider secret, if a public URL is required by the submission form.
- [ ] Paste the final-answer blocks into the actual form and adapt only field labels or word limits.
