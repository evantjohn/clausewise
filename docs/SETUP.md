# Setup and reproducibility

The public application is a local, curated-only demonstration. Do not enter API credentials: they are not required or read by its request path. It has no `--enable-live` option, and its application factory rejects attempts to enable provider requests.

## Run

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock.txt
npm --prefix design-preview ci --ignore-scripts
npm --prefix design-preview run build
PYTHONPATH=src .venv/bin/python -m clausewise.commercial_api
```

Open `http://127.0.0.1:8800`. Uvicorn binds to loopback; FastAPI serves built assets and the API. A missing frontend build produces a clear build instruction rather than an empty application. If port 8800 is occupied, stop your own previous local instance before launching another; do not expose this prototype on a public interface.

`requirements.txt` pins the direct runtime dependencies. `requirements.lock.txt` records their resolved versions from the fresh runtime check. The npm lock pins the frontend graph, including optional platform-specific packages. These are tested environment records, not proof of support for every Python/OS combination or a cryptographically hash-locked Python distribution. Verified platform and installation qualifications are in [EVIDENCE.md](EVIDENCE.md).

## Development and regression tests

```sh
.venv/bin/python -m pip install -r requirements-dev.txt
PYTHONPATH=src .venv/bin/python -m pytest -q
npm --prefix design-preview test
npm --prefix design-preview run build
.venv/bin/python -m pip check
```

The operational test suite uses local synthetic files and mocked model clients. Private authoring/evaluator and historical-interface tests are intentionally excluded. Do not compare its count directly with the larger historical private suite.

For frontend iteration, run the Python server and `npm --prefix design-preview run dev` in separate terminals. Vite binds to loopback port 5173 and proxies the local API. The ordinary built application needs no separate frontend server.

## Temporary records

Normal application navigation retains each matter's record and drafts. Replacing a complete assessment requires confirmation and resets that matter's decisions. Browser refresh starts a new client session; server restart or inactivity expiry removes temporary records. Export JSON before closing or restarting. Export is not a persistent authenticated approval service.

## Optional model adapter

`engine.py` retains the UI-independent, full-context adapter for deliberate developer integration. `requirements-model.txt` declares its optional SDK. Installing that SDK does not enable model requests in the public application. Calling the standalone adapter requires explicit arguments and confirmation and may incur charges; it is outside the credential-free demonstration and has not been live-verified in this independent project.

No `.env` loader, upload service, hosted backend, external authentication or database is required. Original assessment files and evaluator specifications must not be added to make the application work.
