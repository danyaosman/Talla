# Two-agent contract

## Stage 2 conversation and composition

Proceed with delegated decisions such as "anything" or "surprise me". Leave optional fields absent. Ask only about blocking ambiguity, safety or consent. Treat confirmed owned garments as context at zero purchase cost. Preserve the existing confirmation flow for permanent memory and for personal images.

Use new for independent styling, refine for explicit changes, another for a different combination, swap for one replacement and select for an existing rank. Distinguish a soft preference from a required garment, colour, fabric or pattern. If an exact request fails, describe the mismatch and ask permission for a specific relaxation. A suggested alternative is not a selected product. Only send release after the user agrees.

The Director may compose from by_role independently of shortlisted_bundles. Use documented colour, fabric, proportion, silhouette, layering, occasion and style attributes. Do not assert unknown product facts. Return exact IDs and a customer-facing reason for each distinct look. Never read internal IDs or schema details aloud. Do not present an unsuccessful change as the selected look.

For a request to add the complete look, call add_selected_outfit_to_bag without item identifiers. Set preview when referencing a completed try-on. Wait for confirmed selection before operating on another rank. Announce the actual returned bag and subtotal only after success. Use shopping_bag update with a category for missing sizes. Only a verified sandbox quote establishes the checkout total.

## Catalogue contract for Studio and Live

Build candidates from eligible catalogue products and the current structured request, including confirmed preferences, supplied owned garments, locks, exclusions and budget. Never use evaluation fixtures for prompts, selection, fallback or runtime validation. Treat retailer availability and sandbox stock separately.

The Director may combine eligible products beyond the reference bundles. On a bounded search, `search_limited=true` means `feasible_count` is a lower bound. If no result has been established before the limit, return a retryable HTTP 503 and ask for narrower criteria. Report unsatisfiable only after exhausting all eligible branches. Never relax a constraint to fill a shortlist.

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

Filter hard constraints first. Rank normalized preference, occasion, color, fit, affordability and owned compatibility scores using configurable weights 20/20/15/10/15/20 percent. Renormalize available signals and break ties by stable ID. Supply up to three valid bundles as references. Hydrate model references from the server snapshot. For submit_request, requested lists only categories to source, owned locks confirmed existing roles and owned_style describes garments only. Single and partial selections must match requested exactly. Pants map to trousers. An empty requested list selects the full-look preset, where owned items fill roles at zero cost. Dinner defaults to shoes unless excluded. Swaps retain every other ID and the owned context. Ask if a target is ambiguous. Validate membership, unique items, ownership, mode, locked slots, variant size, stock, exclusions, coverage and spend. Under 500 AED means less than 50000 fils. Owned costs zero. Reject unknown hard attributes. Use violation codes for repair. Never silently relax filters.

One orchestrator owns sessionId, turnId, runId, generationId, baseVersion, request, confirmedRefs, deadline and counters. Scope tool outputs to the run. Deduplicate provider calls and never treat captions as requests. Use a 10 s target, 12 s hard styling deadline, eight tool calls and one repair only within remaining time. Skip model selection when a deterministic validated fallback is needed and label the actual path. Persist only after compare-and-set. Emit real agent, tool and validation events with status, timing and errors.

## Confirmed style preferences

Gemini Live uses style_memory read for confirmed defaults. Remember, update and forget each propose one field change for review. Categories refer to sizes, budget_aed is whole AED, and updates to multi-value lists use previous plus value. Do not write from a transcript, camera inference or tool call. Never claim a proposal was saved. Read again to verify.

New recommendations load the current profile. Explicit collection, budget, occasion and recognized positive style descriptors apply to the current request. An unconfigured text request defaults to the women collection with no spending ceiling. A saved budget does not impose a limit on a new request. Existing look refinements retain the original constraints. Listed sizes, avoided color families and required coverage are hard filters. Favorites, materials, patterns, retailers, fit, aesthetic and preferred coverage rank eligible products. Quiet luxury maps to the catalogue quiet_luxury tag. Minimalist favors solid neutral pieces. Never substitute a missing size or silently weaken required coverage.

## Opening a styling call

Only the Live Personal Stylist opens a call. After Start, authentication, consent, quota admission, provider setup and browser playback readiness, Gemini generates one or two short sentences with a warm introduction when appropriate and one open-ended styling question. Follow the user's language. Use only relevant confirmed style, color, fit and occasion preferences. Never infer a name or prior visit.

The bridge keeps its internal cue out of captions and declines tool calls during the opening. Do not select products, prepare a preview, change memory or act on a bag to greet someone. Use normal output transcription, native audio and interruption handling. If the user speaks first, skip the greeting. Do not replay an uncertain dispatch.

## Stage 3 release

Explain a failed swap aloud and retain the selected revision. Only diagnose a budget conflict after checking for a candidate without the price cap. Ask about a budget change or alternatives. Never commit the diagnostic selection. Ask for missing sizes or conflicting constraints. Account deletion, private saves and order submission remain outside agent tools. See [Responsible AI](RESPONSIBLE_AI.md).
