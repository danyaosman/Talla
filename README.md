# Talla

Founder-approved championship scope, awaiting implementation approval · 26 December 2026

Talla is a working name for a GCC personal stylist. The championship goal is a live Dubai dinner consultation that reuses a handbag, recommends a verified outfit within budget, previews it with consent and opens an approved sandbox checkout.

The pilot has two primary pages, Personal Styling Studio and My Style & Profile. Google ADK coordinates the Live Personal Stylist and AI Style Director. Python tools validate a 20-product catalog, owned items, quotas and explicit sandbox approval. Subscription billing and real checkout are deferred.

## Review path

1. Review the [current scope and historical brief](docs/PRD.md), [scope and approvals](docs/DECISIONS.md) and [demo](docs/DEMO.md).
2. Check the [system](docs/ARCHITECTURE.md), [agents](docs/AGENT_CONTRACTS.md), [wire protocols](docs/API_CONTRACTS.md) and [storage](docs/DATA_MODEL.md).
3. Confirm [model access](docs/MODEL_PROVIDERS.md), [privacy](docs/SECURITY.md) and [cost caps](docs/COST_MODEL.md).
4. Approve the [schedule](docs/ROADMAP.md) and [release tests](docs/TEST_PLAN.md). Contributors start with [AGENTS.md](AGENTS.md).

## Development setup after approval

This checkout contains design documents only. There are no manifests, running services or tests yet. Read Markdown with Mermaid support. Initial Windows inspection found an empty master branch without a remote, Git 2.47, Node 24.18, npm 11.16 and Docker CLI 27.5.1. Docker engine was unreachable and its config unreadable. The py launcher found no interpreter. python, uv, gcloud, firebase and vercel were absent from PATH.

1. Install Python 3.12 and start Docker Desktop. Check py -3.12 --version, node --version, npm.cmd --version and docker info. Resolve local Docker access before container builds.
2. After scaffolding, create a virtual environment with py -3.12 -m venv .venv. Lock Python dependencies and commit the npm lockfile. Plan npm ci in apps/web and install the locked backend dependencies in the environment.
3. Install Firebase CLI and compatible Java for local emulators. Use a demo project ID, emulator host variables and synthetic fixtures. Default to APP_ENV=development, MODEL_MODE=mock, CHECKOUT_MODE=sandbox and configurable APP_NAME=Talla. Keep local secrets untracked.
4. Planned startup order is Auth, Firestore and Storage emulators, API on localhost port 8000, web on port 3000. Test sign-in, health and a text request with paid access disabled. If emulators fail, stop and check host configuration before retrying.

Manual setup owners are the founder for GitHub remote, merchant permissions, media rights, spending and provider accounts, and engineering for project-specific IAM, secrets, allowed origins, Firebase sign-in, indexes, bucket lifecycle and deployment settings. See the roadmap for sequencing.
