# Talla

Day 1 and Day 2 local implementation · 26 December 2026

Talla is a working name for a GCC personal stylist. The championship goal is a live Dubai dinner consultation that reuses a handbag, recommends a verified outfit within budget, previews it with consent and opens an approved sandbox checkout.

The pilot has two primary pages, Personal Styling Studio and My Style & Profile. Google ADK coordinates the Live Personal Stylist and AI Style Director. Python tools validate a 20-product catalog, owned items, quotas and explicit sandbox approval. Subscription billing and real checkout are deferred.

## Review path

1. Review the [current scope and historical brief](docs/PRD.md), [scope and approvals](docs/DECISIONS.md) and [demo](docs/DEMO.md).
2. Check the [system](docs/ARCHITECTURE.md), [agents](docs/AGENT_CONTRACTS.md), [wire protocols](docs/API_CONTRACTS.md) and [storage](docs/DATA_MODEL.md).
3. Confirm [model access](docs/MODEL_PROVIDERS.md), [privacy](docs/SECURITY.md) and [cost caps](docs/COST_MODEL.md).
4. Review the [schedule](docs/ROADMAP.md) and [release tests](docs/TEST_PLAN.md). Contributors start with [AGENTS.md](AGENTS.md).

## Local Studio walkthrough

The current slice is restricted to loopback, Firebase Auth Emulator and synthetic media. Guest identity is temporary. Sign in, accept the local streaming notice, start a test call and switch on the audio and camera samples separately. The generated tone and moving canvas exercise the socket without opening physical devices. Captions are labeled fixture responses. Interrupt playback or end the call to clear the transient transcript. My Style & Profile is a shell. Use no personal information.

### Setup on Windows

Use Node 24, npm, uv and Chrome for browser tests. Run from the repository root. Use the following bootstrap if uv is absent and .tools has not been created yet.

```powershell
python -m pip install --target .tools uv
```

With the project-local uv installation, install the locked dependencies once. If using a global uv, substitute uv for the executable path.

```powershell
$env:UV_PYTHON_INSTALL_DIR="$PWD\.tools\python"
.\.tools\bin\uv.exe sync --locked --python 3.12
npm.cmd ci --prefix apps/web
```

Start each of these commands in a separate PowerShell terminal from the repository root. Wait for the Auth emulator to report ready. Keep the API single-worker and bound to loopback.

```powershell
npm.cmd --prefix apps/web run emulator
.\.venv\Scripts\python.exe -m uvicorn talla.main:app --app-dir apps/api --host 127.0.0.1 --port 8000 --ws-max-size 524289
npm.cmd --prefix apps/web run dev
```

Open [Personal Styling Studio](http://127.0.0.1:3000). Use that exact origin. The API [health endpoint](http://127.0.0.1:8000/health) should report mock mode. Port 9099 must be free for demo-talla Auth. Stop the processes with Ctrl+C before running Playwright. Change NEXT_PUBLIC_APP_NAME before starting Next.js to customize the brand.

### Verification

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe apps/api/talla/probes.py
npm.cmd --prefix apps/web run check
npm.cmd --prefix apps/web test
$env:SOAK="1"
npm.cmd --prefix apps/web test
Remove-Item Env:SOAK
```

Playwright starts and stops all three services. The optional extended test keeps synthetic audio and JPEG traffic running for four minutes and checks server counters. No provider credentials are required.

## Day 1 provider boundary

Python 3.12.16, google-adk 2.17.1, google-genai 3.12.0, openai 3.76.1 and Firebase Admin 7.8.0 were resolved together. See uv.lock and apps/web/package-lock.json for exact dependencies. The offline probe checks request shapes. Pytest exercises both reasoning branches with stub responses. These checks do not establish account access or model output quality.

The CLI also accepts live, gemini, openai or image as individual synthetic probes. External calls require separate approval for costs, target region and model access. Only then set ALLOW_SYNTHETIC_PROBES=yes in a private shell with the matching backend API key (GEMINI_API_KEY or OPENAI_API_KEY) and one verified LIVE_MODEL, REASONING_MODEL or IMAGE_MODEL. The live probe sends a tool request and checks for returned audio. The image probe sends two generated color swatches. No probe tests garment fidelity. Never put credentials in client configuration or commit them.

## Development limits

The local API deliberately rejects other modes. The auth emulator accepts unsigned test credentials and is unsuitable for deployment. Consent, tickets and sessions are short-lived single-process fixtures, lost on restart. This slice has no production authorization, durable recovery, real device capture, AI stylist interaction, catalog or image generation in the UI. [Catalog rights](docs/RIGHTS_AUDIT.md) are pending. Hosted testing, real personal media and paid providers remain gated by the [security requirements](docs/SECURITY.md).
