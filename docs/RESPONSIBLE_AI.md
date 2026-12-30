# Responsible AI and human oversight

Stage 3 API release, 30 December 2026. No store transaction was performed. The [Agent Card](AGENT_CARD.md) summarizes the demonstration.

## Data flow

```mermaid
flowchart LR
  B[Browser Studio and Profile] -->|guest or email sign-in| F[Firebase Auth]
  B <-->|HTTPS bearer token and WSS auth frame| A[FastAPI on Cloud Run]
  A -->|verify token and revocation| F
  A <-->|enabled audio and frames, captions, tools| L[Gemini Live Personal Stylist]
  A -->|constraints and local catalogue| R[Deterministic search]
  R -->|up to 12 garments per role, optional examples and structured context| D[Style Director via ADK and Gemini]
  D -->|up to three independently composed looks| V[Server validation]
  V -->|valid look or clarification| A
  A <-->|catalogue images only| G[Private Cloud Storage cache]
  A <-->|consented still and garments, generated image| N[Gemini Nano Banana]
  A <-->|profile, explicit saves, guest activity, bag, receipts, mappings and usage| S[Firestore]
  A <-->|variant checks, quote, user-approved unpaid draft completion| H[Shopify development store]
  B -->|explicit download| X[User device]
```

The Stage 2 baseline is Git 4628465. In studio.select_look the bounded search provides up to three feasible examples. catalog_director.choose uses the by_role branch to compose independently. The shortlist-only branch serves offline experiments. Each proposal must pass catalogue, exact subtype and colour, role, ownership, size, budget, history and lock checks. The server can return fewer looks if alternatives fail. Budget and occasion are optional. Structured refinements carry requirements forward. Selection changes advance the version and invalidate prior previews and quotes. The existing composition behavior was preserved. The original Stage 3 summary incorrectly described ranking as the Director task.

The Vercel frontend uses the existing two pages. Product images and retailer links can also make browser requests to retailer hosts. Captions and rendered images can remain visible in an open tab. The server cannot erase a screenshot, another tab or a downloaded copy.

## Inventory and retention

| Data | Purpose and location | Removal boundary |
|---|---|---|
| Firebase UID, email if provided, browser sign-in and local acceptance time/version | Authentication, access and policy display | Browser sign-out removes local access and receipt. Account deletion removes Firebase identity. Other devices may retain local state. |
| Enabled microphone and camera frames, generated speech | Browser, API buffers and Gemini Live for a call | Talla does not persist raw streams by default. Pause or end stops input. Provider processing is separate. |
| Captions, requests, structured constraints, call resume handle, selected products | Browser and volatile API session, relevant prompts to Google | Captions clear on refresh. Call handle is transient. Session starts at 15 minutes and may extend during active calls. Replacement, deletion or expiry invalidates the session. Request replay entries expire after 15 minutes. |
| Reference photo and generated preview | In-memory multipart handling, JPEG re-encoding without EXIF, comparison and reuse, Google image editing | Earlier of session expiry and TALLA_MEDIA_MINUTES from upload (default 15). Replacement or photo deletion clears both. Changing looks discards previews. Ending a call alone retains comparison access. Work already sent may finish or incur charges. |
| Saved outfit names and optional generated JPEG | Explicit Save outfit or Save try-on in Firestore | Until individual deletion, account deletion or guest cleanup. Independent copies. No reference photo is saved by the hosted save action. Download is separate. |
| Sizes, preferences and confirmed memory | Current Firestore profile, relevant styling input | Edit or clear in Style Memory. Delete profile removes the document and session, preserving bag and saves. Temporary instructions do not update the profile. |
| Bag, sizes, prices, quote, attempt and receipt | Firestore and development Shopify for order preparation | Quotes valid five minutes. Local records remain until account cleanup. Submitting, draft or unknown orders block deletion pending reconciliation. Shopify retention is independent. |
| Guest UID and last activity | Firestore inactivity marker, refreshed at most hourly | TALLA_GUEST_DAYS defaults to 30. Expired access denied. In authenticated mode /me schedules up to ten expired records per worker per hour, subject to traffic and runtime availability. Provider-linked accounts are skipped. Unmarked historical guests need a separate inventory. |
| Hashed UID and request keys, counters, call leases | Firestore aiUsage for quota enforcement | Daily buckets remain after account deletion. Proposed retention is 30 full UTC days after the bucket closes. This is not implemented. Purge only closed, date-named documents after review, never the current day or the live lease document. Preserve global counters and active deduplication. Hashes are pseudonymous. Call leases have expiry checks. |
| Operational diagnostics | Safe codes, route templates, request IDs and timings | No production lab output or Uvicorn access log. Hosting request metadata, backups and external logging retention require operator verification. |

## Security and trust boundaries

- Hosted origins require HTTPS. WSS checks exact origin, a single-use ticket valid for 30 seconds, Firebase identity, session, version and consent. Private HTTP handlers check revocation and scope data to the verified UID. No client-selected owner or public image URL. Private responses use no-store.
- Firestore client rules deny all access. Server SDKs bypass rules. The catalogue bucket is separate from saved previews. Google Cloud documents [default encryption at rest](https://cloud.google.com/docs/security/encryption/default-encryption). The deployed rules matched the deny-all file on 30 December. Firestore reported a one-hour version window and point-in-time recovery disabled. Backups and key policy were not fully audited.
- API keys and Shopify credentials stay server-side. Production disables lab recording and reduces SDK logging. Validation errors omit submitted values. Unexpected HTTP failures return a safe status and request ID. Provider timeouts and ambiguous orders require status checks before another attempt.
- The runtime now has tallaAuthRuntime for Firebase lookup and deletion, tallaDataRuntime conditioned on the default Firestore database, tallaCacheRuntime for read and create under catalog/ in talla-private-assets, and secret accessor on the Gemini key and the two Shopify secrets individually. The four previous broad project roles were removed.
- Account deletion requires a current bearer token and a sign-in within five minutes for members. Guests use their active anonymous session. The single-worker guard rejects overlapping HTTP activity during deletion. Firestore and Firebase deletion are sequential and can partially fail. After the pending-order check, tallaErasing records intent before removal. A marker blocks normal private requests while /me and DELETE /account remain available. Retry explicitly or wait for the traffic-triggered sweep of up to ten intents over one hour old in authenticated mode. Recovery requires a reachable backend. Multiple workers or overlapping revisions need distributed coordination. Guest cleanup is opportunistic and unresolved orders can delay it.

## Google provider review

The serving revision has no model overrides. The Stage 2 source in lab.py pins gemini-live-1, gemini-3.1-flash-lite and gemini-nano-banana-3. It selects the Gemini Developer API with a server key. Live uses the v1beta endpoint with session resumption enabled. The Director disables the Interactions API. Nano Banana uses generate_content with image parts. No project-side retention or training switch is established by those choices.

Google describes a 55-day abuse-monitoring window for covered content in its [usage policies](https://ai.google.dev/gemini-api/docs/usage-policies). Separate [project logging and sharing](https://ai.google.dev/gemini-api/docs/logs-policy) settings can affect stored prompts, responses and donated datasets. [Gemini terms](https://ai.google.dev/gemini-api/terms) distinguish paid and unpaid data use. Do not infer paid treatment from a model name. For gemini-live-1, [Live session management](https://ai.google.dev/gemini-api/docs/live-session) describes up to 24 hours of active in-memory state and eviction after one hour disconnected. This does not set a deletion time for other Google records. Account deletion cannot recall provider requests.

Founder-confirmed on 30 December 2026 in Google AI Studio: paid API plan, Generate Content and Interactions logging disabled, other optional logging and sharing disabled, no datasets, and a configured 28-day project log window. This setting is separate from Google abuse monitoring and Live resumption. It does not establish zero retention or guarantee exclusion from training. See the [release review](STAGE3_RELEASE.md) for independent Cloud checks.

Retailer image permissions remain unverified. The founder deferred licensing and commercial catalogue authorization for this non-commercial championship demonstration. Demonstration use establishes no permission, retailer partnership or commercial rights. Existing consent requirements for personal media remain in force.

## Human decisions and escalation

The user controls devices, interruption and call termination. The stylist can propose memory edits. The user reviews them before persistence. Capturing, uploading or reusing a photo authorizes a particular edit. Voice can open the preview controls. Each additional dispatch requires consent and quota.

A failed swap retains the last valid outfit. The server checks whether removing only the budget would yield a candidate, without dispatching the Director or committing that candidate. A budget conflict prompts a spoken choice between changing the limit and exploring alternatives. Other constraints, missing sizes, uncertainty or unavailable items require clarification. Stock is unverified until checked. Speech quality and exact phrasing remain model-dependent.

Agents can prepare bags and quotes. Only the authenticated confirmation route accepts the exact quote ID, digest and sandbox mode from the review screen. The server checks ownership, expiry, revision, selected outfit, lines, sizes, prices, mappings, inventory and totals, then reserves submission before writing. Changed data requires review. An uncertain result requires read-only reconciliation and operator review if unresolved. The integration completes an unpaid development draft after on-screen approval. There is no live payment or separate hosted payment page. A valid client request represents approval, not proof of a physical click.

## Focused verification

65 passed across test_auth, test_stage2, test_preview, test_shopping and test_allowance with TALLA_QUOTA_CHECK=1, disposable loopback Firestore, synthetic media, mocked identity deletion, local model doubles and fake Shopify. Coverage includes identity failures, private saves, cross-user isolation, deletion, guest cleanup, budget escalation, stale consent, media timer callbacks, rejection of mock reference saves, preview errors, quote drift, transaction races and quota exhaustion. TypeScript passed with tsc --noEmit --incremental false. The sandbox blocked asyncio loopback and initially caused emulator failures. The repeat used an isolated local emulator with loopback access. The release rerun exposed an unconfigured Firestore mock in the hosted-startup test. After specifying an absent deletion marker, all 65 passed, including late provider completion, interrupted erasure retry, deadline checks before timer execution and changed sizes and quantities.

Production checks used two disposable guest identities. The API passed profile create/read and isolation, 59-item catalogue access, cross-user session denial, synthetic reference read, no-store and deletion, stale-save denial, seeded saved-image isolation and chunk removal, profile clearing, account deletion, rejected old tokens and recovery from a seeded deletion intent. Both guests were removed. No paid requests, generated try-ons or orders were made. Browser layout, actual timed expiry during a long call, paid provider behavior, existing email account sign-in and a live Shopify write were not tested. Historical usage purge, legacy guest inventory and coordination across revisions remain deferred.

## Optional demonstration validation

The founder waived manual local browser acceptance on 30 December 2026. The following items are rehearsal suggestions and have not been marked as passing.

- [ ] Check policy acceptance once, Studio entry, keyboard controls and mobile sizing. Verify a guest understands loss of access on sign-out.
- [ ] Use two disposable identities. Edit and clear memory, save and delete each item, check isolation, then delete profile and account separately. Verify guest expiration with test configuration.
- [ ] In an approved rehearsal interrupt, mute, pause and end. Request an over-budget swap, impossible garment and missing size. Confirm the previous look and spoken choice.
- [ ] Verify photo expiry, replacement, preview cancellation and download separation. Check failures and safe logs without recording personal content.
- [ ] Change a sandbox quote or size. Confirm approval expires and voice cannot submit. Stop before submitting any order unless separately authorized.
- [ ] Recheck the serving revision, production limits and access evidence before the demonstration.
