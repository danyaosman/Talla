# Championship acceptance plan

## Current shopping milestone

Run tests/test_shopping.py with isolated fixtures. Cover cross-owner and stale approval denial, exact budgets, invalid variants, changed stock or pricing, duplicate and competing confirmations, timeout, pending-only receipt and payment guard. Manually verify a single founder-approved Shopify order against Admin before accepting the provider path. Never use a fixture screenshot as store evidence. See [Shopify setup and acceptance](SHOPIFY_INTEGRATION.md).


No application tests have run. Use Pytest with fake providers and Firebase emulators for contracts, transactions and deterministic rules. Use Playwright with synthetic media for browser flows. Disable paid calls by default. Real tests require explicit enablement, approved budget, rights and applicable consent.

| Test | Pass condition |
|---|---|
| Product boundaries | Only Personal Styling Studio and My Style & Profile after authentication. Transcript, cards, preview, cart and activity stay embedded. Keyboard controls and denial states work. |
| Provider and agent boundaries | ADK runs only Live Personal Stylist and AI Style Director as agents. Both reasoning adapters pass the same fixtures. No silent fallback or unrelated model calls for simple advice. |
| Profile and inventory | Change sizes, colors, budget and coverage before filtering. Skip photo. Confirm, correct, reject, save and remove an owned item. Unconfirmed items never enter a look. |
| Catalog | Exactly 20 distinct verified products, independent variant count and documented merchant. Reject duplicates, wrong size, unknown coverage and unavailable variants. |
| Budget | Under AED 500 permits 49999 fils and rejects 50000 and 50001. Bag costs zero. No-match preserves hard constraints. |
| Revisions | Replace shoes only, reject stale completion, retain prior version. Missing essential facts trigger one concise clarification. |
| Reconnect | Force interruption and WSS loss in a four-minute call. Restore request, confirmed bag, relevant context, current and previous looks. No caption replay, duplicate tool execution or repeated purchase. |
| Activity | Match starts, completions, durations, failures and validation to actual runs. Mark mocks, sandbox receipts and missing activity. No private reasoning. |
| Privacy | Deny unauthorized origin, foreign assets, reused tickets, expired snapshots, revoked live access and unconsented uploads. Verify asset and account purge, including derived results. |
| Preview | Conversation continues during render. Block missing rights or consent. Revocation suppresses publication. Bind result to correct version. Test zero quota, one allowed regeneration, second denied, concurrent attempts, lost response and no automatic retry. |
| Sandbox | Reject tampered lines, voice-only approval, changed price or variant, cancellation and expiry. Requote and require fresh confirmation. Concurrent checkout creates one simulated receipt. |
| Failure paths | Denied camera or mic, typed turn, provider timeout, stale session, invalid model IDs, rate limits and spending cap produce clear recovery choices. |

Require three consecutive hosted rehearsals on the presentation device, zero unauthorized actions or cross-user reads and valid references and budgets on every delivered look. Report sample sizes, failures, model versions, cost and actual timings against 3 s speech, 10 s validated look and 30 s preview targets. Review identity, skin tone, proportions, garment colors and cut with consenting participant. Report limitations.

Keep broader PRD evaluation targets as separate follow-up evidence. Three rehearsals cannot establish 90% success or 80% fidelity. Post-championship suites cover Arabic, weather, advanced wardrobe and subscription limits.

## Confirmed style preferences

With the local Firestore emulator running, set TALLA_PROFILE_CHECK=1 for tests/test_preferences.py. Use only its temporary random document and clean it up. Check default isolation, fresh-reader persistence, stale writes, a temporary budget and color, hard sizes, ranking, proposal without mutation, update, forget and clear. Verify GET and PUT deny unauthenticated access. Founder rehearsal uses the same guest across reloads, explicit voice confirmation, dismissal and an independent styling session. Do not start paid provider sessions automatically.

## Stage 3 release

Run the focused Stage 3 checks against disposable loopback Firestore only. Use synthetic images, fake Shopify and mocked identity deletion. The evidence below lists the suites and founder acceptance checks. See [Responsible AI](RESPONSIBLE_AI.md).
