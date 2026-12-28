# Working agreement

Read [scope and pending approvals](docs/DECISIONS.md) and the [brief](docs/PRD.md) before coding. Stay in architecture review until founder approval. Obtain separate authorization for paid billing, purchases, deployment, external transactions and irreversible changes.

- Follow [architecture](docs/ARCHITECTURE.md) and [roadmap](docs/ROADMAP.md). Assign one owner per file. Make small reviewable changes and update contracts and decisions together.
- Use strict TypeScript, annotated Python and Pydantic boundaries. Keep prompts separate from policy. Inject providers and verify SDKs in official docs before use.
- Protect private media and secrets. Enforce ownership, consent, quotas and final purchase approval server-side. Follow [security](docs/SECURITY.md).
- Use labeled mocks by default. Never invent products, stock, orders or activity. Keep real API tests opt-in.
- Follow the [test plan](docs/TEST_PLAN.md). Report what ran, failures and untested paths. Keep branding configurable.

- Before frontend changes, read and follow [the Talla design system](docs/DESIGN_SYSTEM.md). Reuse semantic tokens in apps/web/app/style.css. New brand colors require founder approval.
- Use Talla's official typography from the shared next/font/google layout and [design system](docs/DESIGN_SYSTEM.md). Use Cormorant Garamond 500/600 (font-serif) for headings and editorial text, and Inter 400/500/600 (font-sans) for UI, products, prices and body text. Reuse the centralized typography tokens. Keep the logo as the official image asset.
