# Championship API contract

## Stage 2 Studio and Live changes

- POST /outfits/recommend accepts an optional alternatives integer from 1 to 3 and exact requirements per piece. Each entry has a role and optional garment, color, pattern and fabric strings. A prompt remains required on the HTTP route. The Live adapter can synthesize a neutral prompt when optional details are absent.
- Live submit_request makes section, budget_fils, inclusive, shoes and occasion optional. An omitted budget on a new task produces a null constraints.budget. Strict under uses inclusive=false. Explicit clear_budget removes a previous ceiling during refinement. The Live adapter accepts action, role, rank, alternatives, reject_role, exact and release. Use release only for the named attribute of the targeted role after consent.
- Recommendations carry ranked outfits with validated total_minor and currency. Live returns names, rank, reasons and AED totals. Selecting an existing alternative by rank advances the active version when the rank changes. A failed change may return previous_preserved. The prior recommendation remains available separately. A short result includes a reason when fewer looks could be validated.
- Live add_selected_outfit_to_bag takes an optional preview boolean. The server binds the selected session, outfit ID, version and rank. The tool returns lines, needsSize, subtotalFils and quoteFils where available. The existing bag update, consent, preview and explicit checkout endpoints remain in use.

All paths below use /v1 except health. JSON uses camelCase, opaque IDs, UTC RFC 3339 instants and integer minor units. Verify an active, non-revoked Firebase ID token (private mode also requires password provider and approved UID) and derive owner on every private request. Paid AI requires email_verified unless TALLA_REQUIRE_VERIFIED_EMAIL is explicitly false for judging. Hosted AI reservations use a UTC day, UID, operation and idempotency key. Reject duplicate dispatch with 409, exhausted capacity with 429 and unavailable quota storage with 503. Try-on jobs can report failures in job status. Require Idempotency-Key on POST mutations. Scope by owner, route and body hash. Replay the saved result for identical requests and return 409 for mismatches. PATCH requires If-Match revision. GET returns 200, creation 201, jobs 202 and deletion 204 unless queued.

| Method and path | Input | Response |
|---|---|---|
| GET /health | public | status |
| GET, PATCH /me | profile field patch, null clears | profile, revision, usage |
| DELETE /me | recent authentication | deletionJobId, scoped receipt token (202) |
| GET /deletions/{id} | scoped deletion receipt token | pending, complete or failed |
| POST /sessions | locale, timezone, mode | sessionId, snapshot, expiresAt |
| POST /sessions/{s}/tickets | empty | single-use ticket, expiresAt |
| GET /sessions/{s} | owner only | snapshot per [data model](DATA_MODEL.md), including request, contextSummary, currentLook, previousLook and confirmedRefs |
| POST /sessions/{s}/turns | turnId, text, baseVersion or null | runId (202), poll session for result or clarification |
| DELETE /sessions/{s} | empty | close and cancel |
| POST /sessions/{s}/items | observationId, corrected attributes, confirmed=true, optional assetId and saveToInventory | confirmedRef |
| GET, POST /me/items | list or manual attributes and confirmed=true | confirmed inventory or created item |
| PATCH, DELETE /me/items/{id} | attributes or remove | item or deletion |
| POST /assets | multipart file, purpose, uploadConsentId | assetId, contentType |
| GET, DELETE /assets/{a} | owner only | private bytes or deletion |
| POST /consents | scope, provider, policyVersion, applicable sessionId, assetIds, outfitId and version | consentId, expiresAt |
| DELETE /consents/{c} | revoke | cancel pending use |
| GET /outfits/{o}/versions/{v} | immutable version | Look |
| POST /tryons | sessionId, outfitId, version, photoId, consentId, optional regenerateOf | jobId, status, resultAssetId on completion (201) |
| GET, DELETE /tryons/{j} | poll or cancel | status, optional resultAssetId or deletion |
| GET /shopping | authenticated UID | current sandbox bag, quote or receipt |
| POST /shopping/sessions/{sid} | Idempotency-Key, bagId, revision, outfitId, version and shopping_bag action | updated bag, optional quote |
| POST /shopping/confirm | quoteId, digest, mode=sandbox, authenticated UI only | attempt or confirmed receipt |
| POST /shopping/reconcile | owner, read Shopify only | pending status or receipt |
| POST /shopping/new/{bagId} | owner of completed bag | fresh bag |
| GET /shopping/receipts/{quoteId} | owner only | archived receipt |

Look contains outfitId, version, title, explanation, items[], currency and totalMinor. Each item has source, ref, category, name, imageRef and for catalog items productId, variantId, brand, retailer, url, sizes, selectedSize, priceMinor, availability, verifiedAt and inventoryKind. Quote contains cartId, outfitId, version, purchasable lines with quantities, feesMinor, totalMinor, currency, mode, digest and expiresAt. Show unknown fees as unknown and block real approval until final. The shopping implementation returns bagId and Shopify-calculated costs in integer fils. See [shopping contracts](SHOPIFY_INTEGRATION.md).

## Side effects

Consent scopes are live, capture, photoUpload, preview and recording. Obtain explicit consent before receiving personal media. Preview permission binds the user, provider, photo and all selected references for this version. Verify merchant rights separately. Revocation stops processing and blocks publication. Confirm camera observations via the item endpoint before styling. Temporary items expire with the session.

The browser holds the preview request separately from WSS. A repeated key returns the same attempt (202 if pending). An explicit regeneration uses a new key and references a completed initial attempt for the same version. Permit one child only and enforce session and user limits atomically. Resolve a lost response via snapshot attempt IDs and status. Never silently retry unknown work.

Only sandbox mode is accepted. Construct the entire quote from current server-side revision data. Reject client lines. Recheck price, size, variant, stock snapshot and amount at approval and checkout. Any change invalidates approval and requires a fresh quote and confirmation. A changed variant creates a revision. Reserve approval once and return only the verified Shopify development-store receipt.

Errors carry code, safeMessage, requestId, retryable and optional field names. Use 401 expired auth, 403 policy denial, 404 absent or foreign resource, 409 stale revision or changed quote, 422 invalid input, 429 quota with Retry-After, 503 provider unavailable and 504 timeout.

## WSS /v1/sessions/{s}/live

Check Origin. First JSON frame within 5 s must be auth with idToken, ticket and liveConsentId. Ticket expires in 30 s and binds session and user. No media before session.started. Close 1008 on policy failure, 1009 on oversize and 1011 on internal failure. Reconnect with fresh tickets after 1, 2 and 4 s, then offer text. Restore snapshot first and issue a new generationId. No event replay. Mark activity gaps.

Client JSON uses type, turnId and payload. Accept media.set {mic,camera}, turn.interrupt {}, session.end {} and ping {}. Binary byte 1 prefixes 20 ms mono PCM16LE 16 kHz input, 2 prefixes JPEG up to 512 KiB at 1 fps and 3 prefixes mono PCM16LE 24 kHz output. Ordered audio.start announces generationId and turnId before binary playback. Drop interrupted audio until next valid start. Use HTTP only for typed turns.

Server JSON example

```json
{"v":1,"type":"outfit.ready","seq":14,"generationId":"g1","sessionId":"s1","runId":"r1","turnId":"t1","at":"2026-12-26T14:00:00Z","payload":{"outfitId":"o1","version":1}}
```

| Events | Payload |
|---|---|
| session.started, session.ended, pong | status |
| audio.start, audio.end, caption.delta | speaker, optional text and final |
| item.observed, item.confirmed | observationId, attributes or confirmedRef |
| turn.completed, turn.failed | status, optional clarification or code |
| agent.started, agent.completed, agent.failed, tool.started, tool.completed, tool.failed | name, attempt, optional durationMs, count, code |
| validation.failed, validation.passed | violationCodes, attempt |
| outfit.ready, outfit.updated | outfitId, version |
| tryon.started, tryon.completed, tryon.failed, tryon.cancelled, tryon.unknown | jobId, optional resultAssetId or code |
| cart.ready, purchase.approval_required | cartId, digest |
| checkout.created, order.confirmed | orderId, mode |
| error | standard error fields |

Sequence numbers apply within one connection. Allow null runId or turnId for session events. Deliver actual execution events only. When an HTTP operation runs on another instance, use its persisted status for the UI and label activity gaps. Never infer completion from elapsed time. No private reasoning, raw media or caption persistence.


## Local rehearsal routes

The current local adapters retain snake_case. The championship contract above remains the target. All operations require Firebase authentication.

- GET /v1/catalog returns research metadata including price_minor in fils. Invalid snapshots return 503.
- GET /v1/profile returns uid, profile (including revision), options and categories. PUT /v1/profile replaces the authenticated caller's preferences using the last profile revision. Omitted fields clear. Use null for unset gender, budget_aed, sleeves and length. Empty arrays and an empty sizes map mean no preferences. Legacy modest=true maps to required sleeves and length. Successful writes return uid and the revised profile. A stale revision returns 409. UID in the body is invalid. Storage failure must not fall back to unsaved defaults.
- A memory.proposed event contains action, field and before/after profiles. Only the Studio confirmation sends the reviewed after profile to PUT. No model tool can perform this write.
- POST /v1/outfits/recommend accepts prompt, optional gender, budget_aed, inclusive, structure, shoes, occasion and modest. Returns mode, constraints, feasible_count and up to three validated outfits with total_minor. Empty sets return unsatisfiable. The form uses local ranking.
- The authenticated mock socket accepts style.sample and emits caption.delta and outfit.ready. The isolated Gemini fixture emits outfit.ready after Director validation. Neither flow creates a cart or approval.

### Day 4 session turns

- The mock socket accepts style.sample with turnId and payload.preset (dinner, office, modest). Only server-defined examples enter this path. Captions never trigger work.
- POST /v1/sessions/{s}/turns accepts turnId, text and baseVersion (null before the first look). The local mock completes the bounded run inline and returns 202 with runId. Duplicate keys replay the original reply. Stale versions and reused turn IDs with a fresh key return 409.
- GET /v1/sessions/{s} returns snapshot.version, currentLook and lastTurn with runId, turnId and result or code. Confirm runId before rendering. A refusal preserves the committed look. Session expiry, deletion and process restart discard local state.
- Live submit_request translates structured section, occasion, shoes, budget_fils and inclusive into the server request. Authenticated profile constraints apply before selection. The synthetic test checks the fixture ground truth before spending. The browser receives the validated cards alongside outfitId and version in outfit.ready. The Live tool response contains names, explanation, total and unverified stock status, without personal profile fields or image URLs.
- The isolated paid experiment permits only one selection. On invalid output, fail closed without an automatic paid repair. A second paid call would require a new approved budget. The mock uses the same ADK runner with a deterministic response. The standalone Day 3 form still ranks locally.

See [Studio readiness](STUDIO_READINESS.md).

### Product images

Join talla_catalog_sources.json to talla_catalog.json by product_id. The source image_urls array defines gallery order. The API checks JSON modification times on each catalog read and refreshes the merged snapshot after edits. Catalog and outfit cards in the local demo receive image_count and all listed image_urls regardless of permission metadata. This display exception does not authorize publication or external image editing.

Only image_urls[0] from the source may supply a garment reference. The offline resolver requires a reviewed manifest, verified editing rights and a per-product approval containing source_url and sha256 for the exact local PNG. Reordering the first URL invalidates the prior approval. No fallback to another slide. The browser never selects a model reference. The synthetic image experiment remains separate.

### Manual Chrome test

Port 3013 uses loopback API 8013. GET /me exposes manual and spent. The manual /consents request uses policyVersion manual-1, provider gemini, scope live and explicit microphone and camera booleans. Browser permission is separate. Only enabled devices may stream after Start. Session-scoped media.set may pause and resume within the grant. Server limits are 2500 PCM packets, 50 JPEG frames (640 px longest edge), one session with a 50-second timeout and one Director selection. Credentials stay on the backend. No automatic retry or capture for image generation. End, disconnect and page exit stop tracks.


## Studio try-on implementation

All endpoints use the existing Firebase bearer and /v1 prefix. POST requests require Idempotency-Key. No upload or generation is initiated by a Live tool. prepare_preview emits preview.requested for user confirmation.

- GET /sessions/{s} returns owner-only snapshot fields currentLook, version, rank, photoId, previewProvider and previews. DELETE /sessions clears the caller's temporary sessions on sign-out.
- POST /sessions/{s}/looks takes outfitId, version, rank and optional replaceId. Switching ranks or swapping one eligible item commits a new validated version, invalidates preview permission and discards old results. The other IDs remain locked for a swap.
- POST /consents uses policyVersion photo-1, sessionId, provider and scope photoUpload, capture or preview. For preview also supply assetIds containing the confirmed photo, outfitId, version and rank. DELETE /consents/{cid} revokes the grant and removes affected outputs.
- POST /assets requires the Upload-Consent-Id header before reading the multipart body and the same uploadConsentId in the form alongside purpose reference and file. Returns 201 with assetId, contentType and expiry. GET /assets/{id} requires ownership and returns no-store JPEG. DELETE purges the reference and derived data, or discards a selected output.
- POST /tryons accepts sessionId, outfitId, version, rank, photoId, consentId and optional regenerateOf. Returns 202 with jobId. Replay the same key and body to retrieve the existing attempt. Different keys cannot duplicate the same initial attempt. A regeneration needs fresh consent. GET /tryons/{id} polls actual events and resultAssetId. DELETE marks a discard and suppresses publication, without guaranteeing cancellation of external work.

See [review and manual tests](TRY_ON.md).

## Live playback readiness

After session.started and browser playback readiness, one media.set payload also carries playbackReady=true and speaking (boolean). Early speech suppresses the opening cue. Neither flag grants media permission. The server ignores repeated readiness for the same Live consent. Clients without this signal can still speak first.

## Stage 3 release

Authenticated /v1/looks supports GET list and POST with sessionId, outfitId, version, rank and optional asset identifying a completed generated preview. GET /v1/looks/{id} returns private JPEG. DELETE removes an individual save. DELETE /v1/profile clears session and preferences. DELETE /v1/account also removes saved data, shopping history and identity. Successful deletes return 204. Pending orders return 409. Members require recent authentication. Session snapshots include mediaExpiresAt. See [Responsible AI](RESPONSIBLE_AI.md).
