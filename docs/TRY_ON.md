# Personalized try-on · founder review

## Current shopping milestone

A preview-based add checks the current session, reference, rank and completed outfit revision. Shopping changes never trigger a new image. Neither source photos nor generated images are sent to Shopify. See [Shopify setup and acceptance](SHOPIFY_INTEGRATION.md).


**Accept for local workflow review only.** The mock returns a normalized copy of the uploaded reference. It shows no change in clothing. The real integration has not produced an evaluated output. No paid calls, personal photographs, cloud deployment, commercial checkout or billing changes were used for this implementation.

## Run locally

From the repository root with the existing Python 3.12 virtual environment and installed web dependencies, use three PowerShell terminals. Skip the first command if the demo Auth emulator is already running on port 9099. Skip servers already running on the indicated ports.

```powershell
npm.cmd --prefix apps/web run emulator
```

```powershell
$env:STUDIO_PREVIEW='1'
$env:MODEL_MODE='mock'
$env:VTO_PROVIDER='mock'
.\.venv\Scripts\python.exe -m uvicorn talla.main:app --app-dir apps/api --host 127.0.0.1 --port 8014 --ws-max-size 524289 --no-access-log
```

```powershell
$env:NEXT_PUBLIC_PREVIEW='1'
$env:NEXT_TELEMETRY_DISABLED='1'
npm.cmd --prefix apps/web run dev -- --port 3014
```

## Manual verification

Use [the local Studio](http://127.0.0.1:3014) in Chrome. Choose a nonpersonal test image for the mock. The [reference panel](screenshots/reference.png) and [comparison panel](screenshots/mock-result.png) show the tested interface. Merchant pixels are masked in these screenshots. The colored test graphic is for interface testing only.

| Action | Expected result |
|---|---|
| Sign in as a guest. Under Build a look, request “Men casual separates”. | Validated product cards with the total, item arrows and Try it on. No photo required. |
| Click Try it on or submit “Show me how this would look on me” with a current outfit. | The inline panel opens. The assistant cannot grant permission or generate. |
| Upload a test PNG. Try an invalid file separately. | A local draft appears. Confirm remains unavailable until consent. A corrupt image produces a clear error and leaves the look intact. |
| Alternatively select Use camera. Capture, retake, then discard. | A local camera preview opens on request. No still uploads before separate confirmation. A new camera stream stops on closing capture. An existing Live stream stays under its own controls. |
| Confirm storage and the reference. Return to styling and reopen the same panel. | The current session reference is reusable. Separate provider consent is initially unchecked. |
| Authorize local simulation and click Generate simulated preview once. | Actual job stages appear. Compare before and after shows the original unchanged. Clicking twice reserves one attempt. Retailer links are available. There is no cart implementation to hand off to yet. |
| Choose Replace this item on the first garment or ask “Keep the trousers but change the top.” Confirm the replacement. | A new validated revision preserves the locked pieces or reports no valid alternative. Previous output disappears. The original reference remains available. No new render starts automatically. |
| Request another preview on the revised look, or use Regenerate once on the completed original after renewing consent. | A second explicit attempt consumes the remaining session slot. Switching looks does not reset the allowance. |
| During processing choose Cancel and discard. Try deleting a reference separately. | No cancelled result should appear. Deletion clears that photo and derived outputs. A provider may still process or bill dispatched work. |
| End the call, sign out, or wait for expiry. | Call ending revokes stream consent separately. Sign-out requests deletion of session assets. The 15-minute server deadline applies even after an unclean disconnect. |

## Architecture and scope

The existing FastAPI session holds the trusted look. Standard recommendations and ADK turns share that state. Live prepare_preview and typed requests only prepare the interface. A swap goes through the existing shortlist, local ADK Director and server validation with all other IDs locked. No further paid reasoning call is implied. A confirmed HTTP request creates an independent job. Its result is bound to the session, revision, rank, photo, consent, provider, ordered garment IDs, variants and file hashes. No browser image URL or free-form styling text enters the renderer.

The local API runs in one process with session-private bytes in RAM. No new database or queue. This is the existing emulator model, with no permanent profile photo, cross-restart recovery or hosted object store. The in-process quota and task state reset on restart. Paid slot markers survive. A process crash after dispatch needs manual reconciliation. Job polling survives closing and reopening the panel within the active authenticated session. A fresh anonymous sign-in cannot recover an earlier guest's data.

Mock uses no retailer images and never forwards the reference. A real request must pass the independent authorization gate. It uses the original normalized reference and the entire revised outfit every time. Garment order places base clothing before layers and accessories. Accessory, shoe, abaya and on-model fidelity remain unverified. A preview cannot predict size, physical fit, drape or comfort.

## Catalog readiness

All 30 products have first URLs, with 58 URLs total. All 30 have unverified reuse and editing permissions, none has source permission verified and none has a reviewed local PNG. The stored suitability labels are 17 candidates, 12 historical unassessed entries and one thumbnail. These older labels are not visual verification. No retailer variant IDs are populated. Zero garments are eligible for real editing. The demo's independent display exception does not grant editing rights.

Do not hotlink images to the image model. The resolver uses the existing private .feasibility/catalog/garments/{product_id}.png path, at least 1024 pixels on the long side. Source image_permission, product image_reuse_permission and ai_editing_permission require verified evidence. The separate .feasibility/catalog/approvals.json map is keyed by product ID. Each reviewed entry requires merchant verified, visual_review passed, view garment_only or on_model_approved, exact color, variantId (explicit null only for a reviewed product-level color), source_url equal to the first URL and sha256 matching the PNG. Review on-model suitability before granting this status. Missing or changed evidence blocks the entire request. No remote downloader is needed.

## Real-provider readiness and evaluation proposal

The [model page](https://ai.google.dev/gemini-api/docs/models/gemini-nano-banana-3) documents gemini-nano-banana-3, generateContent, text and image inputs, image and text outputs, and pricing. The [image generation guide](https://ai.google.dev/gemini-api/docs/image-generation#use-14-images) permits up to 14 references with up to ten object and four character references for this model. The service uses one person and defaults to six garments, never more than ten. The [image input guide](https://ai.google.dev/gemini-api/docs/image-understanding) covers JPEG, PNG and WebP. Inputs are normalized to JPEG. The installed google-genai 3.12.0 SDK accepted the IMAGE-only 1K, 2:3 configuration and inline parts in an offline test with a stub transport. This does not prove project access. Prior synthetic probes exhausted their reservations and reported quota problems. No successful single or multi-image edit, measured image cost, generation latency, identity or garment fidelity has been established.

Keep paid mode disabled. Future testing requires separate verified terms and billing, a restricted approved UID, model access and spending approval. The Gemini adapter checks VTO_PROVIDER, VTO_APPROVED_UID, VTO_BILLING_AND_TERMS, VTO_PERSONAL_MEDIA, VTO_SPENDING and VTO_PAID_SLOTS, in addition to the existing isolated Gemini lab gates. No image approval was inferred from the manual Live test. Paid slots default to zero. The server never retries or silently changes providers.

Proposed evaluation, one explicit dispatch per case. Use only reviewed, fully clothed synthetic adult references (1024 × 1536 PNG) and high-resolution matching licensed garments or explicitly synthetic standalone evaluation garments (1024 × 1024 PNG). No realistic person or garment files were provided. Synthetic garments must never be labeled as catalog selections or used to bypass the real Studio resolver. Use a separate isolated evaluation input set with the same provider adapter if rights are still unavailable.

| Case | Proposed files under .feasibility/catalog | Inputs | Review |
|---|---|---:|---|
| A | people/female.png, synthetic/closed-abaya.png | 2 | Face, proportions, full-length silhouette, coverage, realism. An open abaya requires its underlayers. |
| B | people/female.png, synthetic/top.png, synthetic/trousers.png, synthetic/blazer.png | 4 | Identity, palette, patterns, proportions, layering, garment details and realism. |
| C | people/male.png, synthetic/shirt.png, synthetic/mens-trousers.png | 3 | Face, proportions, shirt details, trouser silhouette and realism. |

Budget estimate per image at 4,000 input tokens, 400 thinking tokens and one 1K image is USD 0.006 + 0.003 + 0.0336 = 0.0426. Three cost about USD 0.128. Proposed ceiling USD 0.25 with manual checks between calls. Token usage varies and slot limits alone do not guarantee an invoice ceiling. Stop on failure, unknown outcome or insufficient remaining budget. No automatic regeneration. Record case, input file IDs, authorized product IDs or synthetic labels, model, count, resolution, elapsed time, usage, estimated cost, errors and founder observations for every attempt. None has run.

## Implementation map

- Backend additions in apps/api/talla are preview.py (consent, assets, jobs), preview_media.py (validation and matching), image_provider.py (mock and Nano Banana), and preview_prompt.py (v1 prompt).
- Backend integration changes touch lab.py, live.py, gemini_stream.py, main.py, studio.py and turns.py.
- The Studio uses apps/web/app/try-on.tsx, collection.tsx, page.tsx, api.ts, gate.tsx and style.css. next.config.ts, tsconfig.json and .gitignore isolate the preview build.
- Regression coverage lives in tests/test_preview.py and apps/web/e2e/preview.spec.ts with an updated live.spec.ts assertion for the enabled action. See API_CONTRACTS.md, DATA_MODEL.md and SECURITY.md for boundaries.

## Review decision

Approve or revise the local interaction separately from approving any spend. Hosted rollout remains blocked by rights, paid access, retention and deletion infrastructure, real-device rehearsal and manual evaluation of all three outputs.


## Final regression run

58 Python tests passed. TypeScript checking passed. Nine Chrome tests passed, including four preview workflows using generated nonpersonal fixtures and simulated devices. The opt-in paid Gemini test was skipped. No live image quality or billing measurements were obtained.
