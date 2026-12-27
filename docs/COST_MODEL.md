# Cost envelope

## Current shopping milestone

Shopping CRUD and quote checks add Firestore emulator and Shopify Admin API calls. Store writes are explicit. Alternative garment requests can use the existing Director and live conversation retains its usual provider costs. Bag edits never trigger paid rendering. Respect Shopify throttling. No subscription, checkout charge or payment gateway is enabled. See [Shopify setup and acceptance](SHOPIFY_INTEGRATION.md).


Illustrative USD estimate using published paid rates for [Live 1](https://ai.google.dev/gemini-api/docs/models/gemini-live-1), [Flash Lite](https://ai.google.dev/gemini-api/docs/models/gemini-3.1-flash-lite) and [Nano Banana 3](https://ai.google.dev/gemini-api/docs/models/gemini-nano-banana-3). Refresh the rate table before paid testing.

| Example session | Calculation | USD |
|---|---|---|
| Three minutes mic and camera, one minute reply | 3 × (0.005 + 0.015) + 0.018 | 0.0780 |
| Reasoning and vision combined | 6000 input × 0.25/M + 1000 output × 1.50/M | 0.0030 |
| One 1K preview | 4000 input × 1.50/M + 400 thinking × 7.50/M + 0.0336 | 0.0426 |
| Subtotal | One successful run | 0.1236 |

Ten such runs approximate $1.24 before live text, repeated context, retries, hosting, database operations, storage, network, taxes and fees. Actual usage and invoice reconciliation remain unmeasured. No calls made.

## Pilot controls

Use mock providers by default and a zero paid cap until separately authorized. Example limits for approval are USD 5/day and USD 0.50/session. Use configurable per-session, per-user period and global spend limits. Check the lowest remaining allowance. Limit a session to one initial generation and at most one optional user-requested regeneration. Quotas may reduce either to zero. Regeneration references a completed original for the same version and requires valid consent and a fresh reservation. A new outfit revision does not reset the session counter.

At the same example rates a second identical preview adds USD 0.0426 for USD 0.1662 total. This is an illustration for Gemini reasoning. Configure the selected OpenAI model's rates before enabling it. Reconcile actual provider units, including live context, interrupted requests and uncertain outcomes. Never double-charge an idempotent replay. Never retry an ambiguous provider dispatch automatically.

Use atomic reservations, release known unused amounts and reconcile unknown outcomes before restoring allowance. Stop camera forwarding after confirmation and avoid a separate vision call when the observation is confirmed. Report costs by model, session and user. Technical caps apply without subscription logic. Billing, pricing plans and real commerce are post-championship.
