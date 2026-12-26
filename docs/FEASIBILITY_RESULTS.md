# Real Gemini feasibility results — 26 December 2026

**No-go for Day 3.** The local key loaded and stayed Git-ignored. The batch used synthetic fixtures only. No OpenAI requests, billing changes, personal media, deployment or production catalog changes.

## Measurements

| Experiment | Observed result | Conclusion |
|---|---|---|
| Live Personal Stylist | REST metadata returned 404 for gemini-live-1. Authenticated browser connected to FastAPI. Provider WebSocket handshake failed after 0.640 s with InvalidStatus. One authorized reconnect returned HTTP 404 during WebSocket upgrade after 1.625 s. | No four-minute provider session. Zero input packets, frames, output bytes or function results. |
| AI Style Director | gemini-3.1-flash-lite returned usage for 136 input and 22 output tokens at 2.000 s. Run ended with ValueError at 2.234 s. | No validated outfit. The original failure log cannot establish tool invocation or identify the specific failed check. |
| Single garment | gemini-nano-banana-3 returned HTTP 429. Batch failure recorded at 1.110 s including setup. | No output. |
| Top and skirt | Same model, HTTP 429 after 0.797 s including setup. | No output. |
| Replacement top and same skirt | Same model, HTTP 429 after 1.016 s including setup. Free-tier project/model daily generation quota reported a zero limit. | No output. |

All three distinct image attempts were consumed once. No failed image was regenerated. The zero-limit diagnostic is confirmed for the final request. A retry delay does not establish that a zero allocation will become positive. The .feasibility directory holds synthetic reference images, speech fixtures, attempt markers and sanitized telemetry. There are no generated previews. Identity, proportions, garment color, pattern, silhouette and realism remain unscored.

The [Live model](https://ai.google.dev/gemini-api/docs/models/gemini-live-1) is documented for BidiGenerateContent. A failed upgrade precedes model setup and cannot establish model rejection. Real transcription, audio playback, resampling quality, visual recognition, interruption, compression, session continuity, recovery and response latency remain unverified. The earlier local four-minute mock is excluded.

## Cost and controls

Original estimate USD 0.25–0.50 under a USD 1 target. [Flash Lite list rates](https://ai.google.dev/gemini-api/docs/models/gemini-3.1-flash-lite) applied to the observed 158 tokens give (136 × 0.25 + 22 × 1.50) / 1,000,000 = USD 0.000067. This is a paid-rate equivalent. No usage figures were returned for rejected media requests. No invoice or project-level billing data was available. Do not infer the final bill. Keep reservations intact.

## Follow-up gates

1. Confirm an authorized network and project can upgrade the Gemini Live WebSocket. Check project access and endpoint compatibility before changing models. Repeat the complete timed call and forced resume only with new authorization.
2. Keep the deterministic policy boundary. Log retrieval count and rejection stage separately. Consider enforcing a catalog call before selection and a typed response thereafter. Test with new authorization before adopting this change.
3. Inspect [project quotas](https://ai.google.dev/gemini-api/docs/rate-limits) with the founder. Require nonzero image access and fresh approval for additional edits. Do not switch providers or enable billing automatically.
4. Keep the two-agent and two-page scope. Hosted acceptance remains outstanding.

## Regression and files

Python 3.12.16, ADK 2.17.1, google-genai 3.12.0. Flash Lite and Nano Banana metadata resolved. Live compatibility remains unverified. 20 Python tests passed. TypeScript passed. Both local browser tests passed with the paid test skipped in mock mode. The two real browser attempts failed. The initial browser test waited for disabled controls until timeout. The reconnect test now checks session establishment first.

Changes in df5222e cover apps/api/talla/experiments.py, gemini_stream.py and lab.py, apps/web/e2e/gemini.spec.ts and tests/test_feasibility.py. Diagnostic changes include separate image case selection, model-by-model preflight, safe HTTP status and quota reporting, and explicit rejection of a final response without catalog results.
