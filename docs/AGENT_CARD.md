# Talla Agent Card

| Topic | Behavior |
|---|---|
| Task | Help an adult choose a catalogue outfit within stated constraints, preview it and prepare a sandbox bag. |
| Trigger | A signed-in user starts a call or requests a selection in Studio. No background purchasing. |
| Personal Stylist | Gemini Live receives enabled media, explains choices, requests clarification and invokes structured tools. The user may interrupt, correct, mute, pause video or end the call. |
| Style Director | Gemini through ADK independently composes up to three distinct looks from up to 12 eligible products per role. Up to three feasible examples are optional guidance. Python validates each composition against the catalogue, locks, sizes, ownership, prior selections and total before updating the look. |
| Workflow | Interpret the request, merge structured constraints with the selected revision, filter the catalogue, compose, validate and present. Budget and occasion are optional. Explicit limits persist through swaps. Refine on request. The user chooses whether to preview, save, prepare a bag or review checkout. |
| Tools and sources | Local catalogue and garment cache, confirmed Firestore preferences, session choices, Nano Banana image editing, Firestore bag and Shopify development mappings. Image editing is a tool. |
| Approval | User confirms memory changes, initiates image processing and explicitly saves results. Only on-screen confirmation of the current verified quote can trigger unpaid Shopify draft completion. No agent payment tool. |
| Failure handling | Keep the last valid look, explain conflicts, ask about alternatives and clarify missing sizes. Stop at quota limits. Requote changes. Reconcile uncertain orders without replaying writes. Escalate unresolved records to the store operator. |
| Costs | Gemini Live, independent composition and image generation can incur charges. Hosting, storage and reads can also incur costs. Deployment section C lists daily per-user/global ceilings of 5/25 calls, 5/25 previews and 15/100 selections, one concurrent call and 600 seconds per call. Staging disables global AI allowances. Production values verified by read-only inspection on 30 December 2026. Stage 3 API deployed with unchanged allowances. |
| Limitations | Preview fit is illustrative. Retailer stock and image permissions are unverified. This non-commercial demo implies no retailer partnership. Sandbox checkout cannot pay. Provider retention, model interpretation and speech are outside deterministic guarantees. |

```mermaid
flowchart LR
  U[User] --> L[Live Personal Stylist]
  L --> S[Session and catalogue filters]
  S -->|Up to 12 products per role and optional examples| D[Style Director]
  D -->|1 to 3 independent proposals| V[Python validation]
  V -->|Conflict or missing information| L
  V -->|Accepted revision| B[Selected look and bag]
  B -->|Fresh quote| U
  U -->|Explicit screen approval| C[Server revalidation]
  C -->|Valid quote only| H[Unpaid Shopify development order]
```

See [responsible AI evidence and acceptance](RESPONSIBLE_AI.md).
