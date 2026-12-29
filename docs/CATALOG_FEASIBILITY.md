# UAE research snapshot feasibility — 26 December 2026

## Stage 1 audit, 29 December 2026

The current snapshot has 59 unique products, 35 women's and 24 men's. The original 30 plus 29 supplied expansion records account for all IDs. The expansion metadata declared 30, but the sources and examples referenced TALLA-M-019 without a matching product record. Leave it absent until a complete record is available.

There are 12 tops, 9 trousers, 8 shoes, 7 outerwear, 4 dresses, 3 each of shirts, skirts, abayas, handbags and accessories, plus 2 jeans and 2 belts. Current prices span AED 26-1,300. The 221 retailer size rows include 27 observed unavailable sizes. Another 24 products have no variant rows and receive a sandbox-only unspecified size. All 245 sandbox SKUs matched Shopify and hosted Firestore on readback. This is a point-in-time check, not a stock guarantee.

The offline fixture lives in `tests/fixtures/catalog/`. The lab commands validate the original twelve reference outfits and export `references.json`. Additional scenarios and replacements remain evaluation data. Run the deterministic checks with `python -m pytest tests/test_catalog_lab.py`. The separate real Director evaluation requires paid-test approval.

Local Docker measurements used 1 CPU, 1 GiB, networking disabled and 11 warm runs per scenario. Median times for filtering, generation and shortlist selection were 109 ms for a women's outfit with shoes (31 eligible, 1,024 retained, limited), 46 ms for women's dinner with shoes under AED 500 (390 feasible, exhaustive), and 93 ms for a synthetic 100-fold repetition (3,100 eligible, limited). Peak process RSS was 137 MiB across the run. These measurements exclude network, model latency and concurrent calls.

See [27 December Studio readiness](STUDIO_READINESS.md) for updated results. Earlier findings below are historical.

## Post-credit retry ? supersedes initial results

**No-go for Day 3.** Gemini reasoning now returns real structured results through ADK. The first post-payment B attempt still returned HTTP 402 at 3.328 seconds. The subsequent authorized run returned five responses. Each used one model call and deterministic search and validation. Prices are indexed AED snapshot sums, excluding delivery. Inventory is unverified.

| Scenario | Outcome and selected IDs | AED | Seconds | Tokens |
|---|---|---:|---:|---:|
| A family | Over budget, rejected | ? | 2.265 | 888 |
| B office | TALLA-W-003 satin shirt 380, TALLA-W-004 tailored trousers 299, TALLA-W-010 blazer 239 | 918 | 2.343 | 953 |
| C dinner | TALLA-M-001 linen shirt 280, TALLA-M-008 trousers 199 | 479 | 2.375 | 804 |
| D heat | Over budget, rejected | ? | 1.110 | 579 |
| E budget | TALLA-M-004 polo 174, TALLA-M-008 trousers 199, TALLA-M-012 sneakers 84 | 457 | 1.125 | 1202 |
| F impossible | Prior offline refusal unchanged | ? | <0.001 | 0 |

The five responses used 4,426 tokens with an estimated USD 0.001629 cost. Invoice unavailable. All ten reasoning reservations are consumed, including the initial stalled request. No repairs remained for A or D. Rejected IDs were not retained. B used the last free slot (9). Evidence under .feasibility/catalog/case-A-corrected.json and case-{B,C,D,E}-credit-retry.json.

Both requested post-payment Live retries failed during provider HTTP upgrade with HTTP 404 after 1.297 s and 0.750 s. No provider socket, close code, media or long run. Check WebSocket endpoint and routing independently of reasoning credit. No VTO calls because rights and references remain blocked. Python regression passed 22 tests. Preserve the existing integration. Recommend filtering by complete bundle price before model selection and grounding material claims in catalog attributes.

## Initial run ? historical

**No-go for Day 3.** The authenticated local Studio works. The provider rejected the Live upgrade and reported depleted reasoning credits. No model-selected look or image preview was produced. The previous [synthetic batch](FEASIBILITY_RESULTS.md) is separate. No billing, deployment or architecture changes.

## Provider evidence

The founder reported Cloud Billing setup. API access does not establish a positive Gemini balance. Scenario D returned HTTP 402 with “Your prepayment credits are depleted.” Check the project attached to this exact key in [AI Studio](https://aistudio.google.com/) and its [prepayment status](https://ai.google.dev/gemini-api/docs/billing). No payment or balance change was attempted.

The existing browser, Firebase emulator and FastAPI bridge established their local connection. The google-genai 3.12.0 connection targeting gemini-live-1 failed in 0.625 s at the provider HTTP upgrade with InvalidStatus, HTTP 404. No WebSocket close code exists before upgrade. No packets, frames, output bytes or tool results. The HTTP response gives no evidence of a successful model setup or a rate limit. Investigate the SDK endpoint, version and network routing. Billing alone cannot be isolated as the cause. The same 404 occurred previously. No separate connectivity experiment, model substitution or retry. The conditional long test was skipped. Audio, visual recognition, transcripts, interruption, tool calling, continuity, clean provider termination and Live-to-Director delegation remain unverified. The current Live fixture exposes only check_connection.

## Catalog audit

Read-only inputs in Downloads were talla_catalog.json (primary), talla_catalog_sources.json, talla_outfit_examples.json, talla_catalog.csv and talla_catalog_report.md. The optional spreadsheet was unnecessary. Reproduce offline from the root with PYTHONPATH=apps/api and python -m talla.catalog_lab in the locked environment. Local files are private under .feasibility/catalog. No inventory ingestion.

- 30 distinct product IDs and product URLs, 15 women and 15 men. Mango 11, Zara 9, Massimo Dutti 5, Namshi 4 and Next 1. Category, gender, source, HTTPS syntax, integer AED fils and CSV price checks passed. Prices span AED 26–1300.
- All primary colors recorded. W-004, W-007, W-014 and M-012 have no material. No fiber claim from unknown composition. 16 products have no variant labels. Indexed status is unknown for 16, some sizes observed for 11 and low stock for 3. No live stock or fit guarantee.
- All 12 examples have valid same-gender references, distinct items, complete category combinations and exact totals. Each lacks size information for 1–3 items. references.json records palette, missing sizes and occasion-tag matches. Tags are editorial. Examples are never included in prompts.

| Reference | AED | Styling assessment from metadata |
|---|---:|---|
| Summer daytime | 945 | Light blue and white with linen content. Short sleeves limit coverage. |
| Office tailoring | 1291 | Neutral tailoring. Slit hems need coverage review. |
| Evening silver | 1763 | Black and silver coordinated for evening. Satin fiber unknown. |
| Green day-to-dinner | 903 | Green midi and neutral accessories. No ankle coverage claim. |
| Black evening | 791 | Tonal layering. Sleeveless base depends on blazer. |
| Linen abaya modest ensemble | 1167 | Open front paired with long-sleeved base and long trousers. Opacity unverified. |
| Weekend denim | 531 | Casual polo, denim and sneakers. |
| Linen summer | 740 | White and brown linen separates align with heat preference. |
| Smart-casual city | 541 | Pastel and navy coordinate. Cap makes it more casual. |
| Business tailoring | 2098 | Dark tailored layers and loafers suit formal styling. |
| Relaxed evening | 1141 | Neutral jacket and dark separates. Wool may be warm outdoors. |
| Quiet luxury casual | 925 | Beige and brown coordinated with dark shoes. |

## Style Director

Python retrieves candidates before the ADK 2.17.1 Style Director call to gemini-3.1-flash-lite. Only selected metadata goes into the prompt. Validate returned IDs, groups, required sizes, coverage and integer price sum. The test uses separate upper and lower garments. A–D allow optional outerwear. E and F require shoes. Coverage in A means long sleeves plus long or maxi bottoms. D explicitly uses shirt M and trousers 40. B and C use office comfort and dinner appropriateness as soft preferences. No example IDs supplied as answers.

| Case | Candidate count | Minimum AED / cap | Feasible base combinations | Real result |
|---|---:|---:|---:|---|
| A modest family | 8 | 368 / 1500 | 6 | Reserved once. Stalled beyond 60 s. Stopped without response telemetry. Dispatch unconfirmed. |
| B Dubai office | 9 | 341 / 1200 | 8 | One attempt. HTTP 400 in 1.985 s. Provider rejected additional_properties in generation_config.response_schema. |
| C men's dinner | 7 | 388 / 800 | 9 | One attempt. HTTP 402 in 1.391 s. |
| D heat | 4 | 458 / 900 | 2 | One attempt. HTTP 402 in 2.468 s. Depleted prepayment. |
| E budget | 12 | 457 / 557 | 12 | Offline only after 402. |
| F impossible | 12 | 457 / 456.99 | 0 | Deterministic refusal under 1 ms. Zero model calls. |

One catalog retrieval per evaluation. No real repair attempts. No generated IDs, totals or styling justifications passed validation. Minima are offline feasibility calculations only. For example, TALLA-M-004 knit polo AED 174 + TALLA-M-008 slim trousers AED 199 + TALLA-M-012 court sneakers AED 84 = AED 457. This establishes the F refusal independently of model output. See offline.json for requests and complete candidate lists. case-B/C/D/F.json contain attempt details.

Simplified the wire schema after B while retaining strict validation locally. Real success remains unverified. One corrected A and B attempt each was approved and held pending usable credit. Keep original reservations intact. Do not repeat C or D without authorization.

## Image and end-to-end gates

manifest.json records the product, original URLs, retailer, permission state and blockers. 18 primary URLs, 17 unreviewed candidates, one thumbnail-only product and 12 without URLs. No verified AI editing or reuse rights. Five targeted HEAD requests only. W-001, M-003, M-006 and M-008 returned HTTP 200 image/jpeg. W-003 returned 403. No bypass, downloads or retailer image transfers. Pixel dimensions, pose, visibility, occlusion, garment-only status and correspondence are not established by headers.

- A uses TALLA-W-009, Namshi Black Linen Abaya, AED 169. Missing image and permissions. Requires underlayer.
- B and C require validated Director IDs. Every women's bottom lacks direct imagery. No confirmed rights even for men's shirt and trouser candidates.
- Supply licensed front-facing PNGs under .feasibility/catalog/garments/<full-product-id>.png with evidence permitting Gemini processing. Exact-ID and hash gates must pass before use. No substitutions.
- Supply .feasibility/catalog/people/female.png and male.png. Use realistic synthetic or explicitly authorized adult full-body references with neutral pose, visible face, natural proportions, good lighting, simple background and at least 1024 px on the long side. Record separate consent for external processing.

Zero gemini-nano-banana-3 calls. The workflow stopped before authorized image resolution. No qualitative renderer was invoked or validated. Identity, proportions, silhouette, length, coverage, colors, pattern, layering, coherence and realism remain unscored. No output implies fit or size accuracy.

## Cost and regression

Proposed USD 0.30–0.60 under a USD 1 target using published [Live](https://ai.google.dev/gemini-api/docs/models/gemini-live-1), [reasoning](https://ai.google.dev/gemini-api/docs/models/gemini-3.1-flash-lite) and [image](https://ai.google.dev/gemini-api/docs/models/gemini-nano-banana-3) pricing. No billable token counts were returned. Actual charges unknown, including the stalled A attempt. No image spend initiated.

22 Python tests passed, including offline ADK repair, rejection and rights checks. TypeScript passed. Two local browser tests passed and the paid test skipped in mock mode. The separate real smoke test failed. Changes are confined to apps/api/talla/{catalog_lab,catalog_director,gemini_stream,lab}.py, apps/web/e2e/gemini.spec.ts, tests/test_catalog_lab.py and this report.
