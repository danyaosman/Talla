# Championship system design

## Stage 2 styling flow

Live translates conversation into typed changes. The authenticated session coordinator resolves a change against the selected look and its saved constraints. A new independent task starts with current profile preferences. A refinement inherits omitted requirements. A replacement removes one selected product from consideration, fixes the other IDs and evaluates the whole purchase total. Changing selection advances the version and invalidates preview state. An unsuccessful turn leaves the last valid look available.

Catalogue filtering uses retailer colour labels and normalized garment subtypes for hard requirements. Stored colour families and editorial styling tags inform preferences. The bounded search below supplies evidence of feasibility. The Director receives an eligible product pool grouped by garment role, up to 12 entries per role, with up to three feasible references. It composes one to three looks in one quota-controlled request. The server checks pool membership, previous signatures, exact requirements, ownership, locked products, roles and the full total for each result. Invalid output never becomes an active look. The next user turn can request changes. No automatic paid retry is enabled.

The existing preview, shopping and checkout services use the selected revision. A whole-look addition uses session ownership, server catalogue facts and sandbox mappings. Size ambiguity remains unresolved until the user chooses. Checkout continues to require a fresh quote and on-screen approval. Stage 2 composition reuses existing services and collections. Stage 3 stores explicit saves, guest activity and deletion intents in Firestore.

## Production catalogue and bounded search

Studio caches only `data/catalog/talla_catalog.json` and `talla_catalog_sources.json`. The loader validates product identity, AED prices, source URLs, image lists and variant data. Studio, preview preparation, bag validation and sandbox mapping share this snapshot or its image manifest. Offline evaluation separately reads `tests/fixtures/catalog/talla_outfit_examples.json`.

After request and profile filtering, group eligible products by role and sort by price and ID. Resolve owned roles, required categories and locked replacements before traversal. For each allowed outfit shape, reserve the minimum cost of remaining roles before considering the next garment. Integer fils preserve strict and inclusive budget boundaries. Interleave shapes and batches of first garments, varying price order across branches. No full Cartesian product is stored.

Search retains up to 1,024 valid candidates and examines up to 4,096 partial or complete paths. Filtering and sorting still scale with catalogue size. A bounded search can miss better alternatives. Among the optional feasibility examples, the highest ranked match stays first. The next two slots reward new products, style tags and price variation. These shortlisted references guide composition. The server validates each composed result again.

## Current shopping milestone

FastAPI shopping.py and bag.py share a deterministic shopping service between Live and Studio. checkout.py exclusively handles on-screen authorization, attempt reservation and receipt reconciliation. shopify.py holds Admin API credentials server-side. shop_catalog.py validates the original snapshot and maps sandbox SKUs. Use Firebase Auth and Firestore in one project for private hosting and isolated emulators for development. The [entry flow](DEPLOYMENT.md) verifies the active Firebase identity and configured access policy before mounting either page. Cloud Run uses one worker with ephemeral sessions, Firestore usage transactions and a private GCS garment cache. See [Shopify setup and acceptance](SHOPIFY_INTEGRATION.md).


One Next.js application uses strict TypeScript, Tailwind and shadcn/ui. Personal Styling Studio embeds the live assistant, transcript, outfit cards, revision controls, fitting preview, cart, approval and Agent Activity. My Style & Profile holds preferences, sizes, optional budget, saved looks and privacy controls. Wardrobe editing is deferred. Authentication is an entry flow. Use keyboard-accessible dialogs, captions, responsive layouts, reduced motion and configurable branding.

```mermaid
flowchart LR
  W[Two-page Next.js client] --> F[Firebase Authentication]
  W -->|HTTPS and WSS| A[FastAPI modular monolith]
  subgraph Backend
    A --> B[LiveBridge]
    B --> L[Live Personal Stylist]
    L --> O[Structured session context and search]
    A --> O
    O -->|Eligible pools up to 12 per role and optional references| D[ADK Style Director]
    D -->|Up to three independent looks| T[Python validation and policy]
    T -->|Clarification or validated revision| L
    A --> T
    T --> R[Async preview adapter]
  end
  L <--> G[Gemini Live]
  D <--> M[Gemini 3.1 Flash Lite]
  R --> I[Gemini Nano Banana 3]
  O --> C[59-product catalogue]
  T -->|Reviewed quote and explicit user confirmation| H[Unpaid Shopify development order]
  T --> S[Firestore and private Cloud Storage]
```

## Proposed layout

| Path | Ownership |
|---|---|
| apps/web/app | Routes, shells and locale resources |
| apps/web/features | Studio, media playback, profile, fitting, cart and activity |
| apps/api/talla/api | FastAPI routes, auth dependencies, WebSocket codec |
| apps/api/talla/live | Session lifecycle, bounded media queues, cancellation |
| apps/api/talla/agents | ADK definitions, workflows and prompt templates |
| apps/api/talla/domain | Tools, ranking, validation, sandbox commerce and quotas |
| apps/api/talla/providers | Live, inference, catalog and image adapters |
| apps/api/talla/data | Repositories, transactions and private objects |
| apps/api/talla/jobs | Deletion and expiry cleanup only |
| apps/api/talla/telemetry | Event projection, timing and metering |
| packages/contracts | Generated OpenAPI types and versioned event schemas |
| tests, evals, infra | Pytest, Playwright, scenarios, Dockerfile, rules and indexes |


## Execution and recovery

Use Python 3.12, Pydantic and async I/O. ADK coordinates delegation and tool results. LiveBridge manages the provider stream independently of model reasoning and image I/O. Profile hydration precedes retrieval. Use the [agent contract](AGENT_CONTRACTS.md) for call limits. The Director proposes garment IDs. Live can request bag preparation through deterministic tools. Only authenticated user requests can grant consent, regenerate or approve a sandbox cart.

Use separate bounded inbound media and playback tasks. Flush interrupted audio, drop stale camera frames and reject superseded results by generation and turn. Enable supported Live context compression and test four minutes of video. Stop camera forwarding after item confirmation unless explicitly continued. A disconnect closes media, invalidates the old connection and cancels pending styling. Fetch the [snapshot](DATA_MODEL.md), restore structured constraints and relevant context, and obtain a new ticket. Never replay recorded speech or invoke tools from restored context.

For preview, launch an independent async HTTPS request from the Studio without awaiting it in the audio loop. Keep the job in session memory and reserve hosted quota before dispatch. The preview service defaults to a 165-second deadline. Poll status after disconnect. An ambiguous result stays unknown until reconciled. Do not automatically dispatch again. Publishing requires current consent and association with the requested immutable version. Deletion and expiry cleanup remain independently recoverable.

The hosted deployment uses one web deployment and one backend container on Cloud Run with direct WSS, Firebase Auth, Firestore, private GCS, Secret Manager and redacted logging. Keep environment credentials separate. Check health, request timeouts, rollback and cleanup before hosted use. No additional agent services, queue for rendering, vector database or billing integration. Add new catalogs and providers behind existing interfaces.

## Confirmed style preferences

Both profile editing and conversational confirmation use the existing authenticated profile resource. REST and Live share the same Firestore profile store, using hosted Firestore in production and the emulator locally. Firestore reads for asynchronous styling run off the audio event loop. The Style Director receives filtered products, feasible references and applicable preferences. Do not introduce another memory agent, transcript store or database. The original process-only values cannot be recovered after the old process exits.

## Live call startup

Each new Live consent creates an in-memory opening decision on the authenticated session. A ticket or connection generation does not reset it. A new intentional Start creates fresh consent even when reusing an outfit session. The server claims the decision before awaiting network I/O. Reconnecting within the same consent never retries a dispatched or skipped opening. Existing call timeout, ownership checks, revocation monitoring and quota admission still apply.

The browser reports playback readiness once after provider setup. During the handshake it keeps up to 500 ms of consented microphone PCM in memory. A local energy check lets early speech take priority without waiting for a timer. Normal Gemini voice activity detection and barge-in continue during playback.

For gemini-live-1 on BidiGenerateContent, the bridge adds opening guidance and a limited confirmed profile snapshot to system instructions. It sends one user-role control turn through send_client_content with turn_complete=True on the connected session. See [Google Live API capabilities](https://aistudio.google.com/docs/live-api/capabilities). No history seeding, separate inference endpoint or speech service is required.

## Stage 3 release

The existing API worker owns temporary media and consent. privacy.py adds owner-scoped Firestore saves and traffic-triggered guest cleanup. Cloud Storage continues to cache catalogue images. No new service or agent. My Looks now displays saved selections and generated previews. See [Responsible AI](RESPONSIBLE_AI.md).
