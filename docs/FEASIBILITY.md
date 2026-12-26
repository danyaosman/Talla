# Gemini feasibility batch · 26 December 2026

Founder authorized one synthetic Gemini batch targeting USD 1. No billing changes, personal data, deployment, OpenAI spend or production catalog. The live batch is closed. Read [measured results](FEASIBILITY_RESULTS.md) before considering another batch. Do not retry consumed attempts. Keep Day 3 on hold.

## Configuration

Create .env.feasibility beside README.md in a local editor. Save exactly one line, GEMINI_API_KEY followed by an equals sign and the private value. Never paste credentials into chat or frontend files. The backend reads this file only for opted-in tests. An existing GEMINI_API_KEY environment value takes precedence. No other dotenv file is required. Verify with git check-ignore -v .env.feasibility .feasibility/results.jsonl.

Use PowerShell from the repository root. Firebase Auth uses demo-talla at 127.0.0.1:9099. TALLA_LAB=1 isolates web and API on 3011 and 8011. Playwright sets NEXT_PUBLIC_LAB=1 for its web process. MODEL_MODE defaults to mock. External calls require both real mode and ALLOW_SYNTHETIC_PROBES=yes. LIVE_PROVIDER, REASONING_PROVIDER and IMAGE_PROVIDER default to gemini. LIVE_MODEL, REASONING_MODEL and IMAGE_MODEL must match the approved IDs below. The offline OpenAI selection adapter remains available without OPENAI_API_KEY.

## Run order

Run each command separately. Stop on failure. Use only the generated speech files. Review model access at preflight and costs after each stage.

```powershell
$env:PYTHONPATH = "apps/api"
powershell.exe -NoProfile -File scripts/voice.ps1
.venv\Scripts\python.exe -m talla.experiments fixtures
$env:TALLA_LAB = "1"
$env:MODEL_MODE = "real"
$env:ALLOW_SYNTHETIC_PROBES = "yes"
.venv\Scripts\python.exe -m talla.experiments preflight
.venv\Scripts\python.exe -m talla.experiments director
npm.cmd --prefix apps/web test -- gemini.spec.ts
.venv\Scripts\python.exe -m talla.experiments images
```

To disable, stop the processes, set MODEL_MODE=mock and remove ALLOW_SYNTHETIC_PROBES from the shell. A running session can retain credentials.

## Estimates and controls

| Candidate | Limit | Example USD |
|---|---|---|
| [gemini-live-1](https://ai.google.dev/gemini-api/docs/models/gemini-live-1) | 270 s, one planned provider resume, 13500 audio packets, 270 frames, 90 s received PCM, one tool | 4.5 min audio and video input plus 1.5 min output about 0.117 before text and context |
| [gemini-3.1-flash-lite](https://ai.google.dev/gemini-api/docs/models/gemini-3.1-flash-lite) | One ADK run, two calls, 512 output tokens each | 6000 input and 1024 output tokens about 0.003 |
| [gemini-nano-banana-3](https://ai.google.dev/gemini-api/docs/models/gemini-nano-banana-3) | Three 1K edits without automatic retries | 0.0336 per output plus input and thinking, about 0.128 total at 4000 input and 400 thinking tokens each |

Batch estimate USD 0.25–0.50. Exclusive attempt files in .feasibility remain consumed on failure. Never clear them to retry without approval. Local limits cannot guarantee dollar enforcement. Review [project spending controls](https://ai.google.dev/gemini-api/docs/billing) and [rate limits](https://ai.google.dev/gemini-api/docs/rate-limits). Reconcile billing against results.jsonl without double counting cumulative usage.

## Evidence

- Live uses OS-synthesized 16 kHz mono PCM, 20 ms packets, generated JPEG and 24 kHz playback resampled by Web Audio. Physical devices stay off. Verify captions, red circle recognition, tool result, interruption and keyword recall after provider resume. Record first PCM arrival after last nonzero input packet, elapsed time, errors and usage. Browser transport success cannot prove compression activation.
- ADK must invoke search_catalog and validate known IDs, size M and strict spend below 50000 fils. Offline fixture selected rose and gold at 43000 fils. Real execution pending.
- .feasibility/reference-0.png is a procedural clothed adult mannequin. References 1–3 are a striped burgundy top, pleated navy skirt and teal replacement. Inspect preview-0.png (top), preview-1.png (top and skirt) and preview-2.png (replacement and same skirt). Score identity, proportions, color, pattern, silhouette and realism separately. All pending. This proxy cannot establish real human fidelity.
