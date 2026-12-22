# Third-party notices

The project licences apply to the owner's independent material only. Dependencies retain their upstream terms. This is a **source-only release**: no wheel, native library, node_modules tree, container or prebuilt frontend bundle is redistributed.

The [dependency inventory](../third_party/dependency-inventory.json) records the verified runtime, test/optional dependencies and npm lock entries, with hashes of collected [licence texts](../third_party/licenses/). Dependency metadata is not a vulnerability or ownership certificate.

| Component | Observed licence / scope |
|---|---|
| pypdfium2 5.15.2 | Apache-2.0/BSD-3-Clause wrapper; PDFium BSD-style plus build-specific third-party notices. Full collected wrapper/build notices are retained. |
| Pillow 13.0.0 | MIT-CMU and bundled component notices, retained in its supplied licence. |
| Pydantic 2.14.4 / pydantic-core 2.50.5 | MIT. |
| FastAPI 0.168.4 / Uvicorn 0.58.0 | MIT / BSD-3-Clause. |
| React / React DOM 19.3.1 and scheduler | MIT. |
| diff 8.0.4 | BSD-3-Clause. |
| Vite / Vitest / plugin-react | MIT; TypeScript 5.9.3 is Apache-2.0. |
| Lightning CSS 1.33.0 and platform packages | MPL-2.0, build tooling. Using an unmodified tool does not by itself impose MPL on unrelated original application files. Distribution of covered software has its own obligations. |
| Test and optional model tooling | Includes pytest (MIT), ReportLab (BSD), HTTPX (BSD), certifi (MPL), and the optional OpenAI SDK (Apache-2.0). The SDK is not a demo runtime dependency or API route. |

## Attribution checks

- Streamlit, PyMuPDF and their reference applications are not part of the candidate runtime. No licence conclusion is made for the historical private assessment application.
- `packaging` retains its LICENSE, Apache and BSD texts, plus notice-only attribution from its parser header. Parser/SPDX source files and bytecode are excluded; a directory named `licenses` does not make its executable contents notice text.
- The installed Rolldown native binding lacks a separate licence file in its package directory. Its parent package's MIT and complete THIRD-PARTY-LICENSE texts are retained. The binding is build-only and is not redistributed here.
- `stackback` 0.0.2 is a test-tool transitive dependency, not part of the application bundle. Its npm package declares MIT, attributes Roman Shtylman, and identifies https://github.com/shtylman/node-stackback as its source. Its tarball has no standalone licence file. No package code is vendored or relicensed by this repository; its declaration/source attribution is recorded rather than inventing an upstream notice.
- Native/platform and bundled-component terms vary. Redistributing installed dependencies, a container, modified covered files or a compiled frontend requires reviewing that exact distribution and preserving applicable notices/source availability. This source-only review does not approve such a distribution.

All collected notices retain their upstream attribution. No font binary is distributed: corpus PDFs reference base fonts and authored source images contain rendered text. The data licence does not grant rights to the underlying fonts or other third-party material.

Primary references: [pypdfium2 licensing](https://pypdfium2.readthedocs.io/en/stable/readme.html#licensing), [Pillow licence](https://pillow.readthedocs.io/en/stable/about.html#license), [Mozilla MPL FAQ](https://www.mozilla.org/en-US/MPL/2.0/FAQ/), and each exact package declaration/licence recorded in the inventory.
