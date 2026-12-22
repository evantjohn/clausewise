# Safety and publication boundaries

The public application is **curated-only**. Its API rejects `mode=live`, its factory rejects `live_enabled=True`, and the documented CLI has no enable-live flag. Provider credentials inherited by a process do not change this behaviour. The runtime requirements do not include the model SDK. The separately retained library adapter is not reachable from the demo; deliberately integrating or changing code is a separate activity, not a supported demo feature.

This prevents accidental model charges through the provided application, not every possible cost from arbitrary developer modifications. Tests assert request rejection and absence of provider calls using dummy configuration and mocked adapters. Real credentials are never needed for verification.

Implemented safeguards include known-source/path restrictions, source-file hashes, bounded PDF/image preparation, serialised PDFium access and resource cleanup, strict structured outputs, page/paragraph-local quotations, review-unit/document coverage, route-specific authority checks and conservative aggregation. The browser escapes contractual text; it does not execute document instructions. Original assessments remain unchanged after counsel actions.

Negotiating position, evidence completeness and human review remain separate. Accept does not satisfy a pending specialist dependency or execute a contract. An action override does not establish another negotiating package's conditions or regenerate the original Sales draft.

These controls do not establish semantic correctness, legal accuracy, complete prompt-injection resistance, safe processing of arbitrary malicious uploads or enterprise security. Native document libraries still have their own attack surface. This release is limited to the supplied synthetic corpus, with no production authentication, rate limiting, durable approvals, confidential-data handling assurance or hosted deployment.

Dependency notices and version locks are not a vulnerability clearance. Reassess dependencies, threat model, provider/data terms, access, retention, monitoring and operational ownership before proposing real-contract use or deployment. A CC licence does not turn the fictional policy into legal advice.

Keep secrets, local captures, personal notes, environments, archives and evaluator-only material outside commits. Ignore rules help but do not protect already tracked files; review an explicit file manifest and staged diff before publishing. The showcase responses deliberately reveal authored reasoning and must not be treated as held-out evaluation data.
