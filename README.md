# Commercial Contract Review Workbench

**Intelligent contract review. Human-led decisions.**

An independent portfolio project by **Evan John**, developed with Codex assistance. A React/TypeScript application and Python review engine turn contractual amendments, negotiating policy and supporting evidence into a structured counsel-review workflow.

The commercial problem: an apparently simple concession can depend on an annual margin threshold, technical capability, an approval's precise scope or wording missing from the redline tracker. A useful review tool must expose those dependencies—not just produce persuasive prose.

**Try it without an API key.** The public application uses twelve labelled, authored demonstrations across eight fictional matters. Its API is curated-only and cannot initiate model requests. The underlying full-context model adapter is retained separately; no live-model accuracy or production deployment is claimed.

![Three-pane workspace showing authoritative wording, proposed counter-language and a Finance dependency](docs/images/workbench.png)

*Ternhaven is an independently authored synthetic matter. The assessment shown is curated, not an observed model response. Screenshots come from the owner’s manual review of the publication candidate; see [image provenance](docs/SCREENSHOTS.md).*

## The application

- Search and filter an eight-matter register; inspect inputs without triggering analysis.
- Review **30 assessment units**: 28 tracker entries and two authoritative DOCX amendments absent from their trackers.
- Compare original and proposed wording with word-level redlines and exact source locations.
- Inspect recommendations, counter-language, policy, conditions and scoped specialist dependencies.
- Record **Accept, Counter, Escalate or Reject**, with rationale, while retaining the original assessment.
- See separate negotiating position, evidence completeness and human-review progress; export a JSON review record.

Accept is not formal approval or execution clearance. An override recalculates provisional status through Python and marks the original Sales draft outdated; it does not silently regenerate reasoning or communications.

## Run locally

Prerequisites: **Python 3.12** and Node/npm. The verified environment used Python 3.12.16 and Node 26.5.0 on macOS ARM64. No database, cloud account or model credentials are required.

```sh
git clone https://github.com/evantjohn/clausewise.git
cd clausewise
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock.txt
npm --prefix design-preview ci --ignore-scripts
npm --prefix design-preview run build
PYTHONPATH=src .venv/bin/python -m clausewise.commercial_api
```

Open **http://127.0.0.1:8800**. Python serves the built frontend and API together. The `design-preview` directory name reflects the interface's development history; it contains the commercial frontend.

The Python lock records the verified runtime's resolved versions, not a universal cross-platform or hash-locked distribution. See [setup and troubleshooting](docs/SETUP.md).

## Try a five-minute review

1. Open **Ternhaven** and inspect sources before loading an assessment.
2. Load **Preferred**. Inspect its availability counter and additional clause 13.3 amendment. On pricing, an 18% discount cannot be accepted without current year-specific margin evidence and scoped Finance authority.
3. Record a counsel action and reason. Inspect the preserved original recommendation, unresolved authority and stale Sales warning, then export the record.
4. Replace the complete assessment with **Standard discount counter**. Its protective 10% route does not keep an abandoned concession's Finance dependency pending.
5. Try **Larchmont** for evidenced Premium approvals, **Harrowmere** for a meaningful Reject, **Cairnwell** for unreadable approval evidence, or **Estuary** for coherent alternative packages.

![Matter register populated with synthetic inputs, without invented operational activity](docs/images/matter-register.png)

Normal navigation preserves per-matter records. Replacement requires confirmation and resets that matter's decisions. Sessions are temporary: **export before refreshing, expiry or server restart**. More examples and screenshots are in the [walkthrough](docs/WALKTHROUGH.md).

## Architecture and engineering decisions

```text
React / TypeScript workspace
    → local FastAPI commands and source inspection
    → Python preparation and full-context review boundary
    → Pydantic schemas + deterministic consistency validation
    → immutable assessment + append-only counsel events
    → server-calculated state and JSON export
```

The frontend manages navigation, evidence selection and drafts. **Python owns negotiating rules, evidence checks, approval dependencies and status aggregation.** Legal rules and pricing thresholds are not reimplemented in TypeScript.

The pipeline reconstructs supported tracked DOCX insertions/deletions through ZIP/XML parsing, extracts page-referenced PDF text with PDFium, and prepares bounded scanned-page and PNG evidence. Quotations are checked at exact locations; image readings remain interpretations. Supplementary amendments retain source-derived identifiers instead of invented tracker IDs.

The API checks run identity, event revision and current source version before decisions. Failed assessments retain the prior record. Packages are replaced atomically; a different action cannot establish another route's evidence or approval scope.

The UI-independent engine contains a full-context OpenAI adapter with one explicitly confirmed request and no automatic retry. **The public application does not expose or enable that adapter**, even if credentials are present. The SDK is not a demo runtime dependency. See [architecture](docs/ARCHITECTURE.md) and [safety boundaries](docs/SAFETY.md).

## Testing and validation

```sh
.venv/bin/python -m pip install -r requirements-dev.txt
PYTHONPATH=src .venv/bin/python -m pytest -q
npm --prefix design-preview test
npm --prefix design-preview run build
```

Tests cover source integrity, quotations and locations, every curated package, all four counsel actions, supplementary findings, approvals, original-output preservation, failed commands, source changes, exports and rejection of live requests. Processing is local or mocked and incurs no model charges.

**Passing software tests is not evidence of accurate model reasoning.** Curated outputs are authored from independently defined source-backed outcomes; they are not blind evaluation cases or observed LLM performance. [Verification results](docs/EVIDENCE.md) distinguish candidate tests and browser checks from the larger private development suite and unverified model quality.

## My role and AI-assisted development

I directed product scope, commercial-policy design, negotiating scenarios, human-review controls and acceptance criteria. I reviewed the independently authored corpus, challenged inconsistencies, approved the design and manually installed and tested the connected application. Codex assisted with implementation, test development and iterative corrections.

The project began as a recruitment-assessment prototype. This is a separately developed implementation with newly authored synthetic materials. Original assessment material, private history and evaluator-only specifications are excluded. The existing repository URL is retained for continuity with previously shared applications. [Origins and contribution record](docs/PROVENANCE.md).

## Limits and planned Evaluation Lab

This is a **local synthetic-data prototype**, not a production-deployed enterprise system. It has no authentication, durable approval records, production security assurance or independently established legal accuracy. Document support is bounded; a matching quotation does not prove its inference, and unreadable images cannot establish authority.

A separate, owner-led **Evaluation Lab** is planned for hands-on learning: retrieval, embeddings, comparative experiments and broader evaluation against this full-context baseline. It is not implemented here. Held-out cases remain reserved and outside this showcase. No real-world efficiency gains or statistically established AI reliability are claimed.

## Licensing

Independent code and technical documentation use **MIT**; **CC BY 4.0** applies to the synthetic corpus and curated demonstration materials. Third-party components retain their own terms. See [scope](LICENSING.md), [MIT text](LICENSE), [data licence](LICENSE-DATA) and [third-party notices](docs/THIRD_PARTY_NOTICES.md). 

All contractual examples and organisational records are fictional. Recommendations require human legal review; no output authorises concessions or execution.
