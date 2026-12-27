# Two-agent contract

## Current shopping milestone

Live can call shopping_bag with action get, add, remove, update, replace, clear or quote. Optional items, exclude and owned arrays identify unambiguous catalog IDs or categories. size, quantity, cheaper and preview refine the action. Never supply prices, credentials or approval. Return missing-size options and distinguish catalog subtotal from the quoted sandbox total. A voice order request leads to on-screen confirmation. Director selection preserves locked positions. Only the backend submits orders. See [Shopify setup and acceptance](SHOPIFY_INTEGRATION.md).


Google ADK orchestrates exactly two model-backed agents. Server code validates every tool argument and derives the principal from authentication.

| Agent | Inputs | Responsibilities and tools | Outputs |
|---|---|---|---|
| Live Personal Stylist | Gemini Live audio, camera, user text, approved context and validated tool results | Converse, understand, clarify, identify visible items tentatively, handle interruptions and present results. Delegate via submit_request | Turn patch, tentative observation, spoken explanation and transient captions |
| AI Style Director | Validated patch, profile, structured request, confirmed inventory and base revision | Reason about constraints, retrieve products, compose or refine looks, coordinate preview and shopping via read_owned, search_catalog, validate, prepare_preview and prepare_quote | Clarification, validated look proposal, no-match reason or action requiring user input |

Reasoning uses one configured Gemini or OpenAI adapter. The renderer is a tool. Python services own profile reads, inventory confirmation, catalog facts, money, quotas, revisions, cart state and authorization. Neither agent grants consent or approves checkout.

```mermaid
flowchart TD
  L[Live Personal Stylist] -->|Simple advice| A[Answer]
  L -->|Unconfirmed observation| U[User confirms or corrects]
  U --> P[Merge profile and turn patch]
  L -->|Styling request| P
  P --> D[AI Style Director]
  D -->|Missing essentials| L
  D -->|Create or refine| C[Filter and rank eligible bundles]
  C --> V[Select and validate]
  V -->|One repair if time permits| C
  V -->|Valid| O[Commit new revision]
  V -->|No match| A
  O --> L
  D -->|Preview| I[User consent and quota gate]
  I --> R[Separate image request]
  D -->|Cart| Q[Server quote]
  Q --> H[Explicit user approval]
  H --> S[Revalidate and issue sandbox receipt]
```

## State and limits

Load profile before catalog filtering. Resolve conflicting hard facts with the user. Preserve prior constraints unless explicitly changed. Merge request fields for occasion, local time, location, dress code, maxSpendMinor, currency, inclusive, styles, colors, coverage, fit, sizes, requiredRefs, excludedRefs, categories and mode (owned, mixed, shop). Tag hard versus soft preferences. Inventory requires confirmation, never inference of ownership. A rejected observation produces no item.

Filter hard constraints first. Rank normalized preference, occasion, color, fit, affordability and owned compatibility scores using configurable weights 20/20/15/10/15/20 percent. Renormalize available signals and break ties by stable ID. Shortlist up to three valid bundles for one selection. Hydrate model references from the server snapshot. Require dress or top plus bottom, shoes and requested accessories for the dinner preset. Validate membership, unique items, ownership, mode, locked slots, variant size, stock, exclusions, coverage and spend. Under 500 AED means less than 50000 fils. Owned costs zero. Reject unknown hard attributes. Use violation codes for repair. Never silently relax filters.

One orchestrator owns sessionId, turnId, runId, generationId, baseVersion, request, confirmedRefs, deadline and counters. Scope tool outputs to the run. Deduplicate provider calls and never treat captions as requests. Use a 10 s target, 12 s hard styling deadline, eight tool calls and one repair only within remaining time. Skip model selection when a deterministic validated fallback is needed and label the actual path. Persist only after compare-and-set. Emit real agent, tool and validation events with status, timing and errors.
