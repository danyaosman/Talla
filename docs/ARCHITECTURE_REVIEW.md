> Historical review, superseded by the [founder decisions](DECISIONS.md) on 26 December 2026. Earlier estimates and alternatives below are retained for audit only. Use the [current roadmap](ROADMAP.md) for delivery. Implementation awaits final approval.

# Talla architecture review for founder approval

26 December 2026 | Independent design review | Proposed changes only

**Do not commit to the current P0 in 13 days. Approve a private, adult-only championship pilot conditionally.** A solo founder can plausibly demonstrate one real consultation in 104 focused hours if access, rights and usable media arrive immediately. Missing provider access, a failed fidelity trial or an unavailable catalog changes that verdict. AI assistants can scaffold typed clients, fixtures and tests. They cannot grant rights, evaluate someone’s likeness or eliminate device integration work.

Reviewed the 14 project documents, including the [original brief](PRD.md). There is no implementation, dependency lock or runtime evidence. The estimates below are engineering judgments. No paid calls, package installations, deployments or security tests were performed.

## What the judges should see

One invited adult signs in, confirms size and coverage, speaks about dinner in Dubai and shows a bag. The stylist confirms the owned item, selects a coordinated look from licensed AED variants, explains the price aloud, displays a consented preview, replaces the shoes and asks for explicit on-screen sandbox approval. Show genuine specialist activity, both revisions and a simulation receipt. Text, push-to-talk and capture are recovery options. A recorded preview or text-only rehearsal counts as partial delivery.

## Feasibility and critical path

The [roadmap](ROADMAP.md) allocates every hour. Days 11–13 already consume 24 hours. The remaining 80 include infrastructure, three model interfaces, authentication, browser media, purchase controls, personal data handling and integration. The current scope estimates below include AI-assisted coding and integration within each workstream.

| Workstream | Current scope hours | Pilot budget hours |
|---|---:|---:|
| Access, setup, auth, private hosting | 16–24 | 12 |
| Browser audio, camera, Live tools, recovery | 24–36 | 18 |
| Catalog, constraints, specialist workflow | 20–30 | 12 |
| Studio, revision UI and activity | 14–22 | 10 |
| Preview, consent, private assets, deletion | 18–28 | 12 |
| Sandbox, metering, authorization | 12–20 | 8 |
| Regression, deployment checks, pitch and recording | 20–28 | 16 |
| Total planned | 124–188 | 88 |

Reserve 16 hours for integration failures. These budgets assume a prepared feed, one desktop browser and a founder familiar with Python and React. Even five minutes of manual work per SKU costs 4–8 hours for 50–100 products before permission requests. If the founder must source a feed during the sprint, reduce catalog breadth immediately.

| Window | Deliverable and stop condition |
|---|---|
| Days 1–2, 16 h | Confirm contest rules, Python 3.12 environment, model access, spend, adult eligibility, media rights and cloud approval. Run a hosted authenticated browser call with one tool and a synthetic multi-image edit. Require over three minutes of video, interruption and working output audio. Start feed audit in parallel with waiting for access. |
| Days 3–4, 16 h | Import curated variants, validate constraints and deliver a spoken request through to one real priced card. Reject 50000 fils for “under 500 AED”. If integration fails, spend reserve here before polishing UI. |
| Days 5–6, 16 h | Verify bag confirmation, locked-slot swap, stale turn rejection, reconnect, captions and actual activity. Run a consented participant preview as soon as permitted. Fail the personalized-preview gate if fidelity is inadequate. |
| Days 7–8, 16 h | Complete private preview display, cancellation, purge and sandbox confirmation. Rehearse the entire scenario by day 8. No payment credentials. |
| Day 9, 8 h | Enforce quotas, test ownership, permission denial, duplicate requests, job failures, latency and degraded paths. |
| Days 10–11, 16 h | Reserve for failed gates, device issues and regression. Freeze scope even if spare time remains. |
| Days 12–13, 16 h | Rehearse hosted build, measure results, record with permission, verify pitch, fallback and submission links. |

Day 2 is the investment decision. Without approved access keep synthetic prototypes private and report the missing capability. Without catalog rights use fixtures only for development. Without a safe media path omit personal processing and disclose the demo gap. Do not substitute simulated success.

## Official capability checks

| Claim | Evidence and consequence |
|---|---|
| Python and SDKs | [ADK 2.17.1 metadata](https://raw.githubusercontent.com/google/adk-python/v2.17.1/pyproject.toml) requires Python >=3.11 and google-genai >=2.34,<4. [google-genai 2.34.0](https://pypi.org/project/google-genai/2.34.0/) is a published lower-bound candidate. Use Python 3.12 and resolve both with FastAPI, Pydantic and Firebase Admin in one clean environment. Freeze a tested pair only after live, tool and image probes. A dependency range does not prove support for every new request field. |
| Browser and backend | [Next.js](https://nextjs.org/docs/app/getting-started/installation) requires Node >=20.9, met by the recorded Node 24.18. [FastAPI supports WebSockets](https://fastapi.tiangolo.com/advanced/websockets/). Talla must implement framing, playback, resampling, backpressure and recovery. Check HTTPS, mic permissions, AudioWorklet, speaker unlock, echo and camera rotation on the actual demo device. |
| Live | [gemini-live-1](https://ai.google.dev/gemini-api/docs/models/gemini-live-1) supports BidiGenerateContent, audio/video and function calls. Structured output is unsupported. Treat tool arguments as untrusted. [Capabilities](https://ai.google.dev/gemini-api/docs/live-api/capabilities) cover captions, barge-in, nonblocking calls and PCM. Test 16 kHz input, 24 kHz playback and one JPEG per second. Enable input and output transcription explicitly. Captions do not establish a standalone transcription service. |
| Session lifetime | [Bidi limits](https://ai.google.dev/gemini-api/docs/live-api/session-management) without context compression are two minutes for audio-video and 15 minutes for audio. The three-minute cost example can disconnect mid-demo. Enable sliding-window compression at setup, retain constraints outside the model and test four minutes plus forced reconnect. [Cloud Run timeout](https://cloud.google.com/run/docs/triggering/websockets) is independent. A fresh Live 1 Bidi connection cannot replay model-role history through client content. Restore a sanitized summary using supported setup context. |
| Reasoning and vision | [gemini-3.1-flash-lite](https://ai.google.dev/gemini-api/docs/models/gemini-3.1-flash-lite) supports image input and structured outputs. Use a small schema and validate all IDs server-side. A model cannot verify ownership, hidden garment attributes, stock or fit from an image. |
| Image | [gemini-nano-banana-3](https://ai.google.dev/gemini-api/docs/models/gemini-nano-banana-3) supports editing via generateContent. Select that surface for the spike. No documented guarantee of exact identity, garment fidelity, physical fit or 30-second completion. Test person plus actual dress, shoes and bag together. Check blocked responses, reference ordering and output decoding. |
| Cloud dependencies | [Firebase Storage requires Blaze](https://firebase.google.com/docs/storage/faqs-storage-changes-announced-sept-2024) if using that product. Decide whether to provision a standalone private GCS bucket instead. Confirm billing and IAM for the selected cloud services separately. [UAE availability](https://ai.google.dev/gemini-api/docs/available-regions) gives no project quota or residency guarantee. |

The three proposed IDs are documented. The immediate risk is the assumed behavior around them. There is no evidence yet of an installed, compatible runtime. Verify Python, Docker engine, CLI credentials, HTTPS origin, Firebase authorized domain, bucket region, service identity, secrets, outbound quotas and contest-specific ADK requirements before locking the hosting design.

## Findings and proposed document edits

All changes below require approval. Preserve the original PRD and link it to a dated pilot exception list. Priorities describe impact on the demo.

### Blockers

1. **Privacy before streaming.** [Security](SECURITY.md) and [demo](DEMO.md) focus on the photo gate. The microphone, captions, user preferences and camera can expose personal information earlier. [Gemini terms](https://ai.google.dev/gemini-api/terms) restrict under-18 access and prohibit personal information on services governed by unpaid terms. Confirm service classification, geography, business use and processing terms before real input. Keep the pilot invite-only for verified adults. Use synthetic data until approved. Record separate live, capture, preview and recording scopes. Stop forwarding immediately on withdrawal. Never promise provider erasure based on local deletion.
2. **Retrieval depends on profile.** [Agent contracts](AGENT_CONTRACTS.md) filter by hard constraints while profile and product lookup run together. Sizes and exclusions can arrive too late. Hydrate profile once at session start, merge explicit turn changes and resolve missing facts before filtering. Only parallelize independent reads per [ADK guidance](https://google.github.io/adk-docs/agents/workflow-agents/parallel-agents/). Skip weather entirely. Bind every result to owner, session, turn and expected revision.
3. **Handbag and image permissions are incomplete.** [API](API_CONTRACTS.md) accepts captureRef but has no confirmation operation or durable relationship between a live observation and authorized garment bytes. Add a session-owned item confirmation with assetId, attributes and user confirmation. Require consent covering all selected references, including the bag. Verify merchant rights extend to image editing. Without a usable bag image disclose its omission and obtain agreement before rendering.
4. **Quote integrity.** The API accepts variantIds alongside a revision. Reconstruct all purchasable lines from the current validated revision. Reject omitted, substituted, duplicate and foreign IDs. A size change creates a revision. Bind approval to user, version, amount, currency, mode, expiry and exact lines. Invalidate on revision or price change. Keep approval and sandbox confirmation outside model tools. Concurrent approvals for one cart must yield one simulated receipt. A dated catalog snapshot cannot establish current inventory.
5. **Authorization and expiry.** [Firebase token verification](https://firebase.google.com/docs/auth/admin/verify-id-tokens) does not check revocation by default. Require recent authentication for deletion, verify session state on sensitive operations, expire open sockets and invalidate tickets on logout. [Firestore TTL](https://firebase.google.com/docs/firestore/ttl) is asynchronous. Deny expired reads immediately, including child events and media. Track purge completion independently. Keep image bytes, transcripts and secret-bearing URLs out of logs and browser caches.

### High impact simplifications

| Documents | Proposed replacement and verification |
|---|---|
| [Architecture](ARCHITECTURE.md), [agents](AGENT_CONTRACTS.md) | Keep Live Stylist and one ADK Style Director with deterministic catalog and validation tools. Live emits a typed request patch. Text fallback uses Flash Lite parsing only when needed. Keep seven responsibilities as logical boundaries. Show real model and tool names separately. Confirm contest requirements before cutting independent agents. |
| [Architecture](ARCHITECTURE.md), [tests](TEST_PLAN.md) | Current worst case is 4 s parsing + 2 s retrieval + 3 × 4 s composition = 18 s before network overhead. The workflow stops at 12 s and the goal is 10 s. Precompute valid bundles, send the best three to one selector and allow at most one repair only with remaining budget. Return a deterministic valid bundle with templated rationale on timeout or report no match. Never relax constraints. |
| [API](API_CONTRACTS.md), [agents](AGENT_CONTRACTS.md) | Remove duplicate text submission paths. Use HTTP for typed turns, WSS for media and transient events. Deduplicate by session and turn across all routes. Map provider function-call IDs to runs. On interruption cancel the run, flush playback and reject stale frames with a generation ID. Never let both a caption and tool call trigger recommendations. Test a late result during a shoe swap. |
| [API](API_CONTRACTS.md), [data](DATA_MODEL.md) | Tickets need atomic single-use storage across instances. Replace durable event replay with current snapshot plus live activity for the pilot. On reconnect show prior completed state and mark any trace gap. Keep only sanitized metrics. Define deletion status for the current 202 deletion response. |
| [Data](DATA_MODEL.md), [architecture](ARCHITECTURE.md) | Use a reviewed versioned JSON catalog in the deployment, joined locally. Retain source, verification time, licensed image mapping, coverage and per-size stock. Defer batch switching, variant indexes and remote URL retrieval. Store private user records, revisions, usage, consent and receipts server-side. |
| [Architecture](ARCHITECTURE.md), [security](SECURITY.md) | For an explicitly non-resumable pilot use a separate awaited HTTPS preview request, insulated from audio, with a durable request ID and reserved usage. On disconnect mark unknown and do not blindly retry. Keep a cleanup mechanism for deletion. If durable generation is mandatory, retain the queue, verify task identity inside the public service, account for [duplicate delivery](https://docs.cloud.google.com/tasks/docs/common-pitfalls) and budget extra integration time. |
| [Costs](COST_MODEL.md), [providers](MODEL_PROVIDERS.md) | The $0.1236 subtotal adds up under the stated assumptions. It excludes repeated context, extra outputs and failed calls. Recheck [rates](https://ai.google.dev/gemini-api/docs/pricing) against measured usage. Stop camera transmission after confirmation. Avoid separate vision calls for confirmed observations. Cap one render per session, disable automatic regeneration and reserve any paid retry separately. Meter per request, including interrupted work. |
| [Decisions](DECISIONS.md), [roadmap](ROADMAP.md), [README](../README.md) | Replace 50–100 launch products with 12–20 rights-cleared products only by approval. Require two complete eligible looks and two compatible shoe alternatives at the demo sizes. Keep a single invite-only studio, sign-in and privacy controls. Defer wardrobe CRUD, Arabic, forecast, saved looks, Stripe, subscription tiers, real checkout, extra providers, mobile optimization and comprehensive tracing. Keep captions, accessibility, deletion and hard caps. |

## Evidence required for release

Update [test plan](TEST_PLAN.md) and [demo](DEMO.md) with three consecutive full hosted rehearsals on the presentation device. Include one four-minute call and one forced interruption. Exercise denied camera, expired ticket, cross-user asset access, revoked consent during generation, duplicate tool delivery, exact budget boundary, invalid variant, changed quote, concurrent checkout and deletion. Require zero unsafe outcomes. Preserve the original broader evaluation suite as a separate product target. Three rehearsals cannot establish 90% reliability or 80% fidelity. Report sample counts, first audible response, time to validated card, preview latency, measured usage and failures separately.

**Decisions requested** — Approve the private adult pilot, smaller authorized catalog, two model-backed roles, snapshot recovery and non-resumable preview trade-off. Confirm event rules, participant and merchant permissions, account region, spending ceiling and hosting authorization separately. Keep the existing architecture unchanged until approval.
