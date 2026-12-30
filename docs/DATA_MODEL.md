# Firestore and private storage

## Stage 2 session data

The session's Turns instance owns version, current, last, pending, seen tool calls and presented signatures. A committed recommendation carries the active intent, rank, locked product IDs for the operation and serialized constraints. These include requested and owned roles, owned_style, exact requirements by role, preferred attributes, exclusions, occasion, an optional integer fils ceiling and inclusive flag. Null budget means no ceiling. The confirmed profile remains separate. A failed exact request can be refined using pending without changing the active preview or bag target.

Signatures are sorted product ID tuples scoped to the styling task. Rejected items use the excluded list. An independent successful new task resets the signature set. This context lasts for the authenticated in-memory session and is not durable across session expiration or process replacement. No transcript or new wardrobe collection is written. The current profile schema has preferences and sizes but no persisted inventory. Owned items come from confirmed session input.

Bag lines retain the originating outfit and version, product hashes, size choice and nullable budget. Existing numeric ceilings still apply. Boundaries are checked against the complete bag and sandbox quote. No Firestore migration, product import or mapping rewrite is required.

## Current shopping milestone

The emulator stores one active shopping state in tallaShopping/{uidDigest}. The state contains authenticated UID, session, bag ID and revision, line origins and validated variants, integer fils, confirmed sizes, owned exclusions, delivery keys, recent events, five-minute quote, approval time and draft ID. A missing size is an incomplete line. An unmapped line cannot be quoted. Firestore document update preconditions reserve the transition to submitting. The orders/{quoteId} subcollection stores receipts. shopifyStores/{domain}/products/{productId} stores mappings separately. Images and transcripts never enter shopping records. See [Shopify setup and acceptance](SHOPIFY_INTEGRATION.md).


U means users/{uid}. Reject cross-owner references, expired records and inactive accounts. Server-only access. Use random IDs and UTC server timestamps. Check expiry on reads before asynchronous cleanup.

| Collection | Fields and queries |
|---|---|
| users | auth UID, accountState, locale, region, currency |
| U/profiles | current preferences, sizes, style, colors, fit, coverage, budget, exclusions, optional referenceAssetId, revision |
| U/items | confirmed attributes, source, optional assetId, scope, sessionId, confirmedAt, expiresAt. List saved items by updatedAt |
| U/assets | purpose, private objectKey, mime, bytes, state, expiresAt |
| U/consents | scope, provider, policyVersion, sessionId, assetIds, version, grantedAt, revokedAt, expiresAt |
| U/sessions | snapshot below, status, expiresAt |
| U/tickets | single-use digest, sessionId, expiresAt and consumedAt. Consume atomically |
| U/outfits | latestVersion, sessionId, updatedAt |
| U/outfits/{o}/versions | immutable item facts, selected variants, price snapshots, totalMinor, constraints, explanation, parentVersion, catalogVersion |
| U/tryons | requestId, sessionId, outfitId, version, parentAttemptId, consentId, state, resultAssetId, usage reservation |
| U/carts | revision, canonical lines, fees, amount, currency, digest, state, expiry |
| U/approvals | cartId, digest, version, sandbox mode, expiresAt, consumedAt, revokedAt |
| U/orders | cartId as unique key, sandbox receipt and timestamp |
| U/usage | session and period counters, reservations and measured usage by request |
| U/requests | route, idempotency key hash, body hash, resultRef, expiry |
| deletionJobs | restricted cleanup progress, scoped receipt digest, expiry |

## Recovery

Snapshot contains structured request including hard and soft constraints, profile revision, confirmedRefs, pending observation metadata, contextSummary, unresolved clarification, active turn, generationId, latest run status, current and previous version pointers, preview attempt IDs and cart state. Hydrate both looks from immutable versions. Keep only relevant context such as “keep the bag, replace shoes”. Exclude transcripts, media, secrets and model reasoning. Revalidate current permissions, deleted references and prices on resume. Never restore an approval from client state.

Commit a revision, prior pointer and stale approval invalidation together against the expected generation and version. Reject late callbacks. Invalidate approvals on price or variant changes even without a new user turn. Reserve each attempt and enforce one regeneration atomically. Store ambiguous outcomes for reconciliation. Keep network calls outside transactions.

## Catalog and media

Use one versioned reviewed JSON snapshot with exactly 20 distinct products at launch. Keep cardinality out of the schema. Product fields include internal and merchant IDs, merchant, brand, name, description, category, subcategory, tags, coverage, fit, source URL, verification timestamp, authorized image references and rights records for display and editing. Variants have stable IDs, productId, size, color, currency, priceMinor, stock status and verifiedAt. Count variants separately. Reject duplicates, missing rights, invalid money and stale or incomplete hard attributes. Label dated availability. Expose search and variant lookup through a Python interface for future feeds.

Private objects live under users/{uid}/{purpose}/{assetId}. No image bytes in Firestore. Purge objects, children and derived previews on deletion, including references in summaries. Retain only sanitized metrics. Verify recursive cleanup and expire deletion receipts.


## Local preview state

One PreviewState per authenticated Session holds consent grants, the normalized private reference, current rank, job identifiers, in-memory idempotency map and private outputs. The parent session supplies UID and expiry. Job records bind request and parent IDs, provider, model, prompt version, photo, look version, rank, ordered garment metadata, variant IDs, asset hashes, states, UTC timestamps, elapsed milliseconds, dimensions, usage, estimated USD cost and sanitized errors when available. No signed URLs, original EXIF, face templates or transcripts are stored in these records.

Lifecycle runs pending, validating, preparing, generating, finalizing and completed. Failed, cancelled and unknown are terminal outcomes. Discard removes the result even if the provider finishes late. Session and user reservations are synchronous within a single event loop. Real dispatch also needs an exclusive local paid slot. This emulator implementation does not offer process-crash recovery.

## Confirmed style preferences

users/{uid}/profiles/current stores an integer revision and a map of confirmed preferences. The map holds optional collection, budget_aed, colors, disliked_colors, styles, fits, preferred_materials, retailers, occasions, patterns, sizes, sleeves and length. Both coverage fields allow prefer or require. Category sizes override top or bottom defaults. A complete replacement with an update-time precondition removes forgotten values. Clearing leaves a revision and an empty map. No raw conversations, photographs or inferred history belong here.

## Stage 3 release

users/{uid}/looks/{id} contains names, saved epoch and part count. image/{index} child documents contain JPEG bytes in 800,000-byte parts. A batch commits or deletes the item with its parts. The API limits a save to 8 MB and checks for 20 existing items. tallaGuests/{uid}.seen tracks approximate activity. tallaErasing/{uid}.started is a server-only deletion intent, removed after identity cleanup. It blocks normal private requests and supports interrupted deletion recovery. Account cleanup removes saved looks, guest markers, profiles/current, tallaShopping/{uidDigest} and its orders before Firebase identity deletion. Hashed aiUsage records remain. See [Responsible AI](RESPONSIBLE_AI.md).
