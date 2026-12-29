# Studio readiness | 27 December 2026

Day 4 update: [Local rehearsal](DEMO.md) uses the ADK runner, authenticated session turns and validated cards. Earlier feasibility measurements below predate the Day 4 ranking changes.

Day 3A passes locally. Day 3B and real Day 4 acceptance remain open. Keep the 20-product gate.

Stage 1 uses only talla_catalog.json and talla_catalog_sources.json in data/catalog. Keep talla_outfit_examples.json under tests/fixtures/catalog for offline evaluation. The older examples and thresholds below describe the original snapshot.

Sign in as guest, search TALLA-W-009 and save the men's section with AED 457 in My Style & Profile. Request “Dinner with shoes” in Studio. At most admits AED 457 and Under refuses it. Mock styling request during a call uses a scripted request under AED 500 without speech recognition.

## Catalog audit

30 distinct product pages from five merchants, 15 per section. Six lack material and 16 lack usable size labels. Of 18 primary images, 17 need visual review and one needs higher resolution. Twelve are absent. Dimensions unverified. Zero verified for display or editing. The local demo displays supplied photos and illustrative swatches. Stock and fit remain unknown.

Provisional subset only. TALLA-W- suffixes 001,003,004,005,006,007,009,010,012,013 and TALLA-M- suffixes 001,003,004,005,006,007,008,010,012,013. M-012 lists shoe sizes 40–44. M-013 and W-012/013 lack sizes. Obtain written rights, inspect originals and verify variants and prices before rehearsing two looks with alternate shoes.

| Offline scenario | Feasible in 30 | Feasible in 20 | First ranked AED in 30 |
|---|---:|---:|---:|
| A family |21|16|537|
| B office |26|13|448|
| C shirt and trousers |9|6|388|
| D summer with sizes |2|2|458|
| E separates with shoes |12|9|457|
| F impossible |0|0|Refused|

## Evidence

404 occurred at HTTP upgrade before model setup. Offline google-genai 3.12.0 and ADK 2.17.1 inspection showed default //ws/google.ai.generativelanguage.v1.GenerativeService.BidiGenerateContent. Developer API, Vertex off, key header, no query or detected proxy, 60 s HTTP timeout and one attempt. Existing Live override removes the trailing base slash and sets v1beta to match the [documented endpoint](https://ai.google.dev/api/live) wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent. See [SDK](https://github.com/googleapis/python-genai/blob/v3.12.0/google/genai/live.py). The pair connected. Neither individual cause is proven.

Existing results.jsonl shows DNS failure then minimal setup in 0.937 s. Browser connected in 1.343 s. In 42.218 s it recorded 2,004 packets, 40 frames, 136,322 output bytes, both transcripts, interruption and one check_connection. Response delays 1,657 and 1,250 ms. Shape check failed. Text-triggered audio, continuity, recovery, four-minute stability and styling delegation remain unverified.

Existing A/B/D bundle retests recorded AED 537/687/458 in 3.000/0.781/0.750 s, one ADK call each without fallback and 3,249 tokens combined. Current offline tests used a Director double. Python passed 31 tests, TypeScript passed, Chrome passed three and skipped paid testing.

## Proposed checks pending approval

Fresh reservations only, one attempt each, stop on failure. Optional minimal setup (20 s), text to audio then browser smoke (50 s). Require audio, captions, visual understanding, interruption, tool, continuity and termination before 245 s streaming (270 s cap). Separate 50 s style session with one ADK selection. Generate local speech using scripts/voice.ps1. CATALOG_LIVE=style restricts selection to the synthetic dinner scenario. Live selection runs in a cancellable task alongside media processing. Verify interruption before wider use. Optional A,D,B repeats and one synthetic image after asset approval.

Estimate USD 0.20–0.40 under requested USD 1 ceiling. [gemini-live-1](https://ai.google.dev/gemini-api/docs/models/gemini-live-1) about USD 0.038 per active minute plus text/context. [gemini-3.1-flash-lite](https://ai.google.dev/gemini-api/docs/models/gemini-3.1-flash-lite) under USD 0.01 for four calls at 4k input and 768 output each. [gemini-nano-banana-3](https://ai.google.dev/gemini-api/docs/models/gemini-nano-banana-3) about USD 0.034 per 1K image plus input and reasoning. Check usage before each stage. Call caps cannot guarantee invoice totals.

A tests image access. B requires review of identity, proportions, colors, pattern, silhouette and realism. Under .feasibility/catalog supply synthetic clothed adult references people/female.png and people/male.png at 1024 × 1536 plus synthetic/top.png and synthetic/bottom.png at 1024 × 1024. Pixel fixtures remain test-only. C requires exact licensed references such as garments/TALLA-W-001.png, garments/TALLA-W-005.png and garments/TALLA-W-009.png at 1024 × 1024 for look A with documented display and AI editing rights. No catalog image calls ran.
