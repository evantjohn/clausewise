# Verification evidence

Software behaviour, browser interaction, authored examples and model performance are different evidence layers. This record does not equate them.

| Layer | Recorded result | What it establishes |
|---|---|---|
| Python operational regressions | **152 passed in 44.25 seconds**, no reported warnings in the final copied-package run after building the frontend. | Curated response/schema/source checks, all packages and actions, approval safeguards, failure preservation, source changes, records/exports and rejection of live requests. |
| Frontend checks | **31 passed**; strict TypeScript and production build passed. | Component rendering, action labels, transport and display behaviour. Two historical design-only transport tests are excluded. |
| Fresh runtime install | New Python 3.12.16 environment; all demo runtime dependencies installed successfully; `pip check` found no broken requirements. | No existing runtime environment was copied or linked. Core imports were verified from the new environment. Public cached wheels were used. |
| Fresh frontend install | `npm ci` installed locked packages into a new dependency directory using cached public tarballs, without lifecycle scripts. Build and tests passed. | A fresh Node dependency installation, not reuse of an existing node_modules symlink. |
| Browser interaction | Bounded Chrome check completed **all eight matters and twelve curated packages**, all four action types, supplementary findings, source inspection, recorded overrides, navigation and JSON downloads, with no page errors or external/model calls. | Real React UI and real Python API through intercepted in-process requests. The first complete interaction pass preceded final wording/wordmark refinements; those do not change business rules. |
| Owner review | Owner reports successful local installation, launch and manual testing of the commercial baseline; subsequently supplied eight publication-candidate screenshots. | Manual captures show the register, Ternhaven assessment/recorded override and all three Cairnwell scanned-page selections. They do not establish a separately measured fresh-install or health-endpoint result. |
| Model/legal quality | **Not established.** | No independent live-model run, statistical reliability, independent legal accuracy or measured commercial benefit is claimed. |

## Installation qualifications

The environment is macOS 26.2 ARM64, Python 3.12.16, Node 26.5.0 and npm 11.17.0. Other platforms and a remote clone after publication remain unverified. Python runtime versions are recorded in the lock; the lock is not a portable hashed wheel distribution.

The new runtime and Node installation succeeded. Installing additional Python test-only packages was blocked by automatic permission-review timeouts. The regression run therefore used existing pytest/ReportLab/HTTPX tooling appended after the new runtime's site-packages. The production dependencies were verified to come from the fresh environment. This is **not a fully fresh development-tool installation**. The normal developer install command is provided; no such test-tool borrowing is part of the application or repository setup.

The exact source-only package was copied into a separate directory and checked again. Before building, it passed 151 tests and correctly skipped the static-serving check. Following the README's locked install/build sequence, it passed all 152; a second fresh offline frontend install also passed all 31 frontend tests and the build. Installed dependencies and generated assets are excluded from the source release manifest.

A first QA bootstrap produced two pytest rewrite warnings because it pre-imported anyio before plugin setup. The final run used normal plugin initialisation and reported no warnings. This was a verification-harness issue, not an application failure.

A new real-socket startup probe was prevented by the execution sandbox and approval timeouts. In-process HTTP checks and the browser exercised the actual API/static assets; the owner previously verified a real local server for the commercial baseline. Do not describe the blocked probe as a new successful listener test.

## Data, tests and original-output preservation

The eight matters have 30 units, including two supplementary amendments. The twelve curated packages are authored from independently defined source-backed outcomes and use the same response-acceptance boundary as model responses. No evaluator specification or original assessment input is required to run this package.

Counters must contain changed response language; route conditions and specialist scope are checked; quotations must match their page/paragraph; unreadable images do not establish approval. Counsel decisions preserve the original classification/reasoning and Sales prose. Overrides recalculate provisional state and mark the original Sales draft outdated. An action-only change cannot silently establish a different commercial package or grant authority.

The historical full private development suite recorded 359 Python/33 frontend passes. It includes authoring/evaluator and historical-interface tests not included here. The public candidate's count is 152/31; the two suites must not be conflated. There are no published held-out cases or model-performance scores.

## Browser and screenshot scope

The interactive check used 1366×768 and 1440×900 viewports. It checked keyboard arrows in contextual tabs, Tab access to source selection, draft retention, dialog Escape behaviour, original/counsel separation and actual downloads. Action-label text/tint contrast met 4.5:1 with icons and text. This is not comprehensive WCAG certification, screen-reader validation or independent counsel user research. At smaller widths or high zoom, further interaction assessment is appropriate.

Screenshots depict labelled curated synthetic states and demonstration counsel events, not real operational activity. Only reviewed image files are proposed for publication; raw QA exports and browser traces are excluded. [Screenshot provenance](SCREENSHOTS.md) records the owner-supplied current-interface captures, selected public images and lossless metadata removal. The screenshot refresh is complete; the earlier twelve-package browser check remains separately qualified. The [verification summary](VERIFICATION.json) records the result layers in machine-readable form.

## Safety limitations

The public API cannot enable a model route even when dummy provider configuration is inherited. The CLI rejects an enable-live flag. The separately retained library adapter is not reachable from the public app and needs deliberate developer integration.

Schemas, quotations and controlled cases do not establish semantic correctness. Model variability, image interpretation, incomplete evidence, format limitations, prompt-injection resilience, usability, dependency vulnerabilities and real-contract security remain material limitations. Sessions are temporary; there is no authenticated approval or durable audit system. No production deployment or confidential-data handling assurance is offered.
