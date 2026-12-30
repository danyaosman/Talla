# Talla decision record

## Current shopping milestone

The founder manages the Shopify import. Match existing handles and SKUs read-only to avoid duplicate products or inventory resets. Retain images in Talla and refresh local mappings on personal API startup when explicitly enabled. Automated catalogue writes are out of scope.

Decision: use actual pending Shopify dev-store orders behind a single authenticated confirmation. This replaces the simulated receipt for the shopping milestone and gives the founder an independently verifiable order. Alternatives were local-only receipts or live retail checkout. Consequences include app credentials, explicit development-store verification, Firestore reservations, pinned API compatibility and manual resolution of uncertain writes. Defer real payments, fulfillment, subscriptions, wardrobe CRUD, saved looks and authorized multi-retailer purchasing. See [Shopify setup and acceptance](SHOPIFY_INTEGRATION.md).


## Founder-approved architecture changes — 26 December 2026

These choices govern championship delivery. They supersede the older [review proposals](ARCHITECTURE_REVIEW.md) and historical instructions in the [PRD](PRD.md). Implementation still awaits final approval. Reasons and alternatives below record engineering trade-offs.

| Decision | Reason | Alternatives considered | Consequences | Deferred functionality |
|---|---|---|---|---|
| Two model-backed agents orchestrated with Google ADK | Preserve conversational and styling expertise with fewer calls | Seven independent agents, one general chatbot | Live Personal Stylist delegates to AI Style Director. Python tools own facts and enforcement | Additional specialists only if justified |
| Gemini Live for conversation, configurable Gemini or OpenAI reasoning, Nano Banana 3 candidate for previews | Match capability to task and retain choice | Single hard-wired vendor, automatic failover | Validate adapters independently. Rendering is a tool. Never switch providers silently | Additional live and fitting providers |
| One Next.js application and FastAPI modular monolith | Minimize deployment and integration overhead | Microservices, separate clients, vector store | Use Firestore, private object storage and replaceable interfaces | Distributed workers and new stores only on demonstrated need |
| Personal Styling Studio and My Style & Profile only | Keep the whole consultation in one place | Separate fitting, cart and account routes | Authentication may precede both. Use panels and accessible dialogs | Additional product pages |
| Exactly 20 authorized, verified products | Bound rights review and ensure genuine recommendations | 12–20 sample, 50–100 launch catalog | Verify products separately from variants, including display and editing rights | Larger feeds and merchant APIs |
| Minimal owned inventory with explicit camera confirmation | Enable reuse without a full wardrobe project | Automatic image ingestion, full wardrobe | Confirm before use. Saving is optional and separate | Advanced tagging, filters and wardrobe automation |
| Snapshot recovery with structured context and immutable revisions | Resume safely without recording conversations | Full event replay, empty reconnect | Restore current and previous look, request and relevant summary. Discard stale work | Historical transcripts and trace replay |
| Non-blocking try-on with configurable quotas and one optional regeneration | Preserve live interaction and control costs | Inline rendering, unlimited retries, one render only | Separate request, explicit consent and quota reservation per attempt | Durable render queue and extra retries |
| Explicitly approved sandbox checkout | Demonstrate safe action without financial exposure | Merchant checkout, automatic purchase | Rebuild quotes on price or variant changes and revoke approvals | Retailer transactions and multi-retailer purchasing |
| Mandatory authentication, consent, rights checks and deletion | Protect personal media and enforce ownership | Public demo, UI-only enforcement | Server gates all sensitive actions. No privacy shortcuts | None of these safeguards |
| Mock-first development and actual activity events | Control spend and show what executed | Paid calls in CI, scripted dashboard | Label mocks and sandbox results. Record real timings and failures | Extended analytics |
| English and AED for the sprint, no billing or weather | Protect the 13-day critical path | Full regional SaaS launch | Externalize strings and currency. Keep technical quotas separate from subscriptions | Arabic, weather, plans, Stripe and remaining [post-championship work](ROADMAP.md) |

## Remaining approvals and inputs

Competition access and deployment preparation are authorized. Deployment, spending and external actions await separate approval. Proposed operating defaults are an invited adult pilot, one desktop demonstration browser, Gemini reasoning first, explicit opt-in OpenAI configuration, 24-hour session expiry, seven-day sanitized diagnostics and a non-resumable render request. Confirm participant eligibility, retention policy, provider terms and region, merchant licenses, approved model access, spending limits and hosting before the corresponding external actions. Confirm contest deadline and submission requirements. Scope approval grants no billing, publication, deployment or transaction authority.

## Founder amendment — 26 December 2026

- Approved a **reduced demo subset** for Day 3A/3B UI and workflow integration using clearly labeled placeholders where retailer image or AI-editing permissions are unverified. No unverified product is marked authorized or sent to image-editing providers. The original 20-product rights-cleared gate remains documented for full authorized catalogue acceptance.
- Approved targeted Gemini Live connectivity diagnostic (`live_diagnostic.py --connect`), browser Live smoke test (`CATALOG_LIVE=smoke`), and three ADK bundle-filtered reasoning retests (A, B, D). All succeeded under the USD 1.00 cap.

## Day 4 implementation scope - 27 December 2026

The founder authorized Day 4 development and local display of supplied catalog photos. Merchant and AI editing rights remain unverified. Use the existing two agents and two pages. The offline call uses scripted input and the ADK runner with a local deterministic model. Running the Gemini speech test requires separate spending approval. No permission to capture personal media, deploy or buy products is implied.

## Manual Chrome test - 27 December 2026

The founder confirmed adult eligibility, region, paid project, review of Google processing and consent for their own voice and camera frames. One manually initiated 50-second Gemini Live session and at most one Director selection are approved. No retries, recording, other participants, deployment or image generation. This exception is isolated from the synthetic and mock modes. Review [Google terms](https://ai.google.dev/gemini-api/terms) and [abuse monitoring](https://ai.google.dev/gemini-api/docs/usage-policies) before any new approval.


## Personalized preview checkpoint

Use the existing single-process session for a private mock rehearsal. The mock echoes the reference without claiming image generation. No additional agent, page, payment or storage service. Keep paid image generation closed pending explicit approval, real access, suitable references, merchant rights and manual review. A changed look or replacement photo can consume the remaining session slot only on explicit confirmation. At most two attempts total, including at most one child of a completed original. See [review](TRY_ON.md).

## Confirmed style preferences

Use the authenticated Firestore profile as the only source of confirmed style memory. A model may propose a change. Explicit on-screen confirmation protects the user against misheard instructions and inferred changes. We considered automatic transcript extraction and browser-only storage. Neither provides the same control or persistence. Competition access supports Firebase anonymous guest sign-in and existing email accounts or private password accounts with a server UID allowlist and provider signup disabled. For judge testing, the founder enabled paid AI with the competition quotas and waived email verification. Require an active Firebase identity and privacy acceptance on the entry form. See [deployment](DEPLOYMENT.md) for approval gates and limits. Existing anonymous profiles stay separate. Defer durable account recovery and wardrobe editing. Stage 3 adds explicit saves.

## Stage 3 release

On 30 December 2026 the founder approved least-privilege IAM remediation and controlled deployment subject to the [release checks](STAGE3_RELEASE.md). Manual local browser acceptance was waived. No authorization for paid inference or orders during checks. Keep the existing two agents and pages, 15-minute media and 30-day guest defaults. Retailer image permissions remain unverified. The founder deferred licensing and commercial catalogue authorization for this non-commercial championship demonstration. Demonstration use establishes no permission, retailer partnership or commercial rights. Existing consent requirements for personal media remain in force.
