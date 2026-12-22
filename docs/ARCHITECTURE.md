# Commercial baseline architecture

```text
React / TypeScript workspace
  → local FastAPI commands and source inspection
  → existing Python source preparation / PDFium adapter
  → labelled curated-response adapter (public API)
  → Pydantic schemas + deterministic consistency validation
  → immutable original ReviewRun + append-only ReviewRecord decisions
  → server-calculated state and JSON export
```

The browser owns navigation, focused amendment, evidence selection and drafts. Python owns classifications, route checks, source verification, dependencies and status aggregation. No negotiating or approval rules are duplicated in TypeScript.

Preparation reconstructs supported numbered DOCX insertions/deletions through ZIP/XML parsing, reconciles tracker entries and preserves supplementary amendments without inventing tracker IDs. PDFium extracts page-referenced text and renders bounded image-only pages under a process-wide lock. PNGs retain source IDs and filenames. Images are interpretations, not independently verified extracted text. Inputs are read-only and constrained to the versioned corpus.

The UI-independent engine also retains a separate full-context model adapter: it includes the entire matter policy and prepared evidence rather than retrieval. Evaluator specifications and authored demo responses never enter model context. This library adapter is not reachable from the public application. Its SDK is an optional dependency, excluded from the demo runtime. The public API rejects live-mode commands and attempts to enable a provider route, even when provider configuration is inherited. The credential-free adapter validates existing curated responses through the same acceptance boundary.

The local API preserves per-matter records, requires run-ID/event-revision checks for commands and rechecks source versions. Failed analyses preserve the prior record. Counsel actions preserve original reasoning and Sales prose, retain unresolved authority and mark the Sales draft outdated after overrides. Selecting Accept does not approve an exception or execute an agreement. Alternative negotiating packages require a complete validated response.

The API binds to loopback in its documented launcher. Sessions are in memory, bounded and temporary, not authenticated identities or durable audit storage. Static serving exposes built frontend assets; it does not publish arbitrary files or evaluator specifications. Source access remains restricted to known matter evidence.

## Module boundaries

| Component | Responsibility |
|---|---|
| `design-preview/src/` | React shell, register, three-pane workspace, source inspection, accessible action controls and export interaction. |
| `commercial_api.py` | Local sessions, command/version guards, read-only source routes, curated loading, counsel commands and static serving. |
| `presentation.py` | Generic projection of prepared matter and review records into UI data; no negotiating rules. |
| `preparation.py`, `pdf_adapter.py` | Corpus-constrained tracked revisions, source IDs, text/page evidence and bounded image preparation with PDFium resource/thread controls. |
| `engine.py`, `models.py`, `validation.py`, `commercial_checks.py` | Structured response boundary, route/evidence checks and provisional state; optional standalone full-context request adapter. |
| `demo.py`, `demo/curated/` | Explicitly labelled authored response packages passed through the engine's acceptance boundary. |
| `human_review.py`, `session.py` | Original-output preservation, counsel events, conservative recalculation and review-record semantics. |

The frozen showcase bytes are preserved. Public input hashes are recorded in [DATA_MANIFEST.json](../DATA_MANIFEST.json), separately from the private authoring/evaluator seals. [PUBLICATION_MANIFEST.json](../PUBLICATION_MANIFEST.json) enumerates the intended source-only release; generated bundles and installed dependencies are excluded.

No retrieval, embeddings, experiment scoring, held-out cases or substantive Evaluation Lab is implemented. That remains a separate owner-led learning phase. The Streamlit reference applications and historical design-only API are not part of the public package. No business-engine rewrite was required for the publication adapter.
