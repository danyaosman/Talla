# Stage 3 release review

30 December 2026. Stage 3 API deployed. See the [Agent Card](AGENT_CARD.md), [data flow and tests](RESPONSIBLE_AI.md) and [rollback targets](DEPLOYMENT.md).

## Execution status on 30 December 2026

The founder authorized Policy Troubleshooter activation and a controlled release. The v3 API and CLI returned effective access decisions. The encrypted baseline matched project, bucket, service and three secret policies, traffic and revision before changes. No project parent was reported. The four original runtime grants were unconditional. The runtime now has tallaAuthRuntime for Firebase lookup and deletion, tallaDataRuntime conditioned on the default Firestore database, tallaCacheRuntime for read and create under catalog/ in talla-private-assets, and secret accessor on the Gemini key and the two Shopify secrets individually. The four previous broad project roles were removed.

The Stage 2 preflight matched 59 product hashes and 245 unique stored Shopify variants including size, colour and price. Docker Linux, authenticated registry pull and push, GitHub dry-run and authenticated Vercel project and rollback target inspection passed. No live stock or store write was tested.

All replacement permissions were added first. Troubleshooter attributed access to the new grants and denied Firebase user creation, database deletion, another database and secret version creation after broad grants were removed. Runtime guest and profile requests passed after the Auth and data role changes. Troubleshooter evaluated the bucket rather than individual objects. An initial isolated probe got 404 for an absent outside-prefix control. Its replacement at zero traffic used a known object and passed catalogue create/read, explicit 403 for outside-prefix read and bucket listing, Firebase lookup, Firestore transaction, query and delete, and startup with all three secret bindings. Both synthetic objects were removed by exact generation. Temporary routing tags were removed.

The Stage 3 image matched all 26 runtime files. Its no-traffic tag returned 400 as expected under the stable-host allowlist. Offline production-host tests used the immutable image and test credentials. Both drain checks found zero unexpired call leases, submitting/draft/unknown orders and erasure intents, with no recent logged writes. Traffic moved directly to 100 percent with no split. Revision configuration matched the baseline apart from image and revision metadata. Production health returned 200, CORS allowed the configured web origin, unauthenticated routes returned 401 and invalid WSS authentication returned 1008.

Production checks used two disposable guest identities. The API passed profile create/read and isolation, 59-item catalogue access, cross-user session denial, synthetic reference read, no-store and deletion, stale-save denial, seeded saved-image isolation and chunk removal, profile clearing, account deletion, rejected old tokens and recovery from a seeded deletion intent. Both guests were removed. No paid requests, generated try-ons or orders were made.

## What was verified

| Evidence | Finding |
|---|---|
| Production metadata | Cloud Run talla-api-stage2-4628465 at 100% in me-central1. Request concurrency 8, revision max instances 1, timeout 3600 seconds. These differ from the one Live call and 600-second application caps. |
| Production allowances | Daily per-user and global limits are 5 and 25 for calls, 5 and 25 for try-ons, 15 and 100 for Director requests. Authenticated access, verified email requirement false. Firebase email and anonymous providers enabled. Web origin https://talla-woad.vercel.app. Shopify enabled, sandbox, real payments false. |
| Git comparison | Stage 2 commit 4628465. Director, catalogue search, turn state, quota, checkout and bag implementations unchanged. Studio adds a failure-only budget diagnostic. Shopping now checks media expiry. The summary discrepancy was documentation only. |
| Local verification | 65 focused tests passed with synthetic media, local model doubles, disposable Firestore, stub identity deletion and simulated Shopify. Includes composition beyond reference bundles, alternative uniqueness, optional inputs, exact constraints, strict budget carryover, owned exclusions, revision-bound shopping, approval invalidation, timeouts and deletion recovery. The local suite used no hosted writes or live speech. |
| Pre-existing changes | scripts/cloud-run.yaml changes per-user calls and previews from 3 to 5. That matches production, but its three global limits are zero and its web origin is pending.invalid. Never deploy this file to the serving service. The existing DEPLOYMENT.md edits describe guest access, auth, limits and illustrative cost estimates. Those edits were preserved. Review the documentation hunks separately. |

## Gemini evidence and founder checks

The active service references Secret Manager version 1 of talla-gemini-api-key. A read-only in-memory equality check matched the sole Gemini-labelled Generative Language restricted key in project gen-lang-client-0670783460. Cloud Billing reported billingEnabled true. No credential, key ID or billing account number is included. The Shopify client ID and client secret also reference version 1. No Shopify secret payload was inspected.

The runtime has no model overrides. Git 4628465 pins [gemini-live-1](https://ai.google.dev/gemini-api/docs/models/gemini-live-1), [gemini-3.1-flash-lite](https://ai.google.dev/gemini-api/docs/models/gemini-3.1-flash-lite) and [gemini-nano-banana-3](https://ai.google.dev/gemini-api/docs/models/gemini-nano-banana-3). These are configured identifiers, not evidence of model availability or specific past requests. Live uses BidiGenerateContent with resumption. The Director uses ADK without Interactions. Image edits use Generate Content.

- The key and active billing link support Paid Services treatment under [Gemini API terms](https://ai.google.dev/gemini-api/terms). Google describes a product-improvement restriction for paid prompts and outputs. Unpaid treatment can permit product improvement and human review. Optional sharing, feedback and project-specific agreements require separate review. This is not a blanket training or compliance guarantee. Keep participation restricted to eligible adults and review the terms for each model, especially image rights and permitted uses. No separate signed exceptions were available.
- [Live session management](https://ai.google.dev/gemini-api/docs/live-session) describes up to 24 hours of active in-memory state for this model, with eviction after one disconnected hour. The two-hour handle rule for earlier models does not apply. Talla keeps the resume handle in memory. The 600-second call cap cannot erase provider context.
- [Abuse monitoring](https://ai.google.dev/gemini-api/docs/usage-policies) describes 55 days for covered data, including possible authorized human review. Separately, [project logs](https://ai.google.dev/gemini-api/docs/logs-policy) can have a configurable window up to 55 days. Datasets can outlive logs. A deleted Talla account cannot recall those copies.
- Qatar and Turkey appear on the [availability list](https://ai.google.dev/gemini-api/docs/available-regions). Regional availability does not establish residency. The application uses the global Gemini Developer API. Google terms allow processing or caching outside Doha. Confirm participant locations and any transfer requirements before accepting media.
- Founder-confirmed on 30 December 2026 in Google AI Studio: paid API plan, Generate Content and Interactions logging disabled, other optional logging and sharing disabled, no datasets, and a configured 28-day project log window. This setting is separate from Google abuse monitoring and Live resumption. It does not establish zero retention or guarantee exclusion from training. The founder inspected the dashboard. Cloud checks independently verified the deployed key and billing association. See [logging controls](https://ai.google.dev/gemini-api/docs/logs-datasets).
- Retailer image permissions remain unverified. The founder deferred licensing and commercial catalogue authorization for this non-commercial championship demonstration. Demonstration use establishes no permission, retailer partnership or commercial rights. Existing consent requirements for personal media remain in force.

## Production access history and rollback reference

Before remediation the dedicated runtime had project-wide roles/firebase.admin, roles/datastore.user, roles/storage.objectUser and roles/secretmanager.secretAccessor. The first includes Auth get/delete and broad data access. The bucket has uniform access and public access prevention enforced. Its returned policy contained legacy project bindings, no direct public grant. No direct runtime binding was found on the three secrets. Access currently comes from the project. Firestore's active cloud.firestore release dated 28 December matched apps/web/firestore.rules after whitespace normalization. It denies all client reads and writes. The server SDK uses IAM. Both storage resources are in me-central1. Firestore reported PITR disabled and a 3600-second version retention window. Bucket soft-delete retention reported zero. Inherited org grants, backups and authenticated negative tests remain unverified.

**Founder approved the restricted grants and incremental removal on 30 December 2026, conditional on Policy Troubleshooter and runtime verification. The grants and removals below are complete. Do not replay them.** Capture current project, bucket and individual secret policies with etags securely before any change. Check for conditional bindings or intervening changes. Use a separate operator for IAM. The proposal is a minimum candidate derived from [Auth permissions](https://cloud.google.com/iam/docs/roles-permissions/firebaseauth), [Firestore RPC permissions](https://cloud.google.com/firestore/docs/security/iam), [storage operations](https://cloud.google.com/storage/docs/access-control/iam-permissions) and [secret access](https://cloud.google.com/secret-manager/docs/access-control). Validate through Policy Troubleshooter and an approved disposable identity before removing any broad grant. The current role set masks missing permissions in positive tests.

```powershell
$p = 'gen-lang-client-0670783460'
$m = "serviceAccount:talla-backend@$p.iam.gserviceaccount.com"
$bucket = 'gs://talla-private-assets'
$secrets = 'talla-gemini-api-key','talla-shopify-client-id','talla-shopify-client-secret'
$old = 'roles/firebase.admin','roles/datastore.user','roles/storage.objectUser','roles/secretmanager.secretAccessor'
$prefix = "expression=resource.name.startsWith('projects/_/buckets/talla-private-assets/objects/catalog/'),title=TallaCatalog"
$db = "expression=resource.name=='projects/$p/databases/(default)',title=TallaDefaultDb"
gcloud.cmd iam roles create tallaAuthRuntime --project=$p --title=TallaAuthRuntime --permissions=firebaseauth.users.get,firebaseauth.users.delete --stage=GA
gcloud.cmd iam roles create tallaDataRuntime --project=$p --title=TallaDataRuntime --permissions=datastore.databases.get,datastore.entities.get,datastore.entities.list,datastore.entities.create,datastore.entities.update,datastore.entities.delete --stage=GA
gcloud.cmd iam roles create tallaCacheRuntime --project=$p --title=TallaCacheRuntime --permissions=storage.objects.get,storage.objects.create --stage=GA
gcloud.cmd projects add-iam-policy-binding $p --member=$m --role="projects/$p/roles/tallaAuthRuntime" --condition=None
gcloud.cmd projects add-iam-policy-binding $p --member=$m --role="projects/$p/roles/tallaDataRuntime" --condition=$db
gcloud.cmd storage buckets add-iam-policy-binding $bucket --member=$m --role="projects/$p/roles/tallaCacheRuntime" --condition=$prefix
foreach ($s in $secrets) { gcloud.cmd secrets add-iam-policy-binding $s --project=$p --member=$m --role=roles/secretmanager.secretAccessor }
```

Firestore needs transaction begin, reads, queries and mutations. Confirm the database condition resolves for the actual RPCs. The cache reads by name and uploads with generation precondition zero. No list, overwrite or delete is needed. Verify Auth revocation and deletion, profile writes, batched save/delete, quota reservations, cache hits/misses and secret injection. Test denial outside the database, catalogue prefix and three named secrets. After separate approval and validation, remove the old unconditional bindings one at a time. Stop on any command error or unexpected denial.

```powershell
foreach ($role in $old) {
  gcloud.cmd projects remove-iam-policy-binding $p --member=$m --role=$role --condition=None
  if ($LASTEXITCODE) { break }
}
```

**IAM rollback** uses the variables above. Restore only original removed bindings, verify recovery, then remove only newly added bindings. Keep unused custom roles unbound until a separately approved cleanup. Never replace an entire policy from a stale snapshot.

```powershell
foreach ($role in $old) {
  gcloud.cmd projects add-iam-policy-binding $p --member=$m --role=$role --condition=None
  if ($LASTEXITCODE) { throw 'Stop and verify IAM recovery' }
}
# After recovery checks only
gcloud.cmd projects remove-iam-policy-binding $p --member=$m --role="projects/$p/roles/tallaAuthRuntime" --condition=None
gcloud.cmd projects remove-iam-policy-binding $p --member=$m --role="projects/$p/roles/tallaDataRuntime" --condition=$db
gcloud.cmd storage buckets remove-iam-policy-binding $bucket --member=$m --role="projects/$p/roles/tallaCacheRuntime" --condition=$prefix
foreach ($s in $secrets) { gcloud.cmd secrets remove-iam-policy-binding $s --project=$p --member=$m --role=roles/secretmanager.secretAccessor }
```

## Deletion, operator escalation and release gates

- Explicit generated saves use JPEG parts of 800,000 bytes, below the [1 MiB document limit](https://firebase.google.com/docs/firestore/quotas). One batch writes up to ten parts plus small metadata. The payload ceiling is 8,000,000 bytes. No original reference or mock echo is accepted. Local expiry checks also run on access after a suspended worker resumes. Cancellation prevents late results from being published. In-flight provider copies cannot be recalled.
- A verified deletion clears sessions and media. An unresolved order blocks data removal. A durable intent prevents normal use during partial erasure. User retry and traffic-triggered recovery are idempotent for missing documents and missing Auth identities. No Shopify mutations are invoked. Recovery depends on traffic, finite batches and availability. Monitor stalled intents. Never reuse a UID with an outstanding intent. No distributed lock protects overlapping revisions. Run one writer, drain before deployment and rollback. Browser sign-out unmounts private views, stops devices and clears local access. Existing guests can accept the updated policy without losing their UID. Verify in two browser profiles before launch.
- Operator review uses the existing Firestore console. In tallaShopping filter state.status for submitting, draft or unknown. Inspect state.updated, state.quote.id and state.draft. Allow at least 120 seconds for an in-progress submission. Use the existing bag status check for read-only reconciliation. In the development store open Orders, Drafts and match the draft ID or both tags talla-championship-sandbox and the exact quote ID. Verify the linked unpaid order, AED total, quantities and variants. No match, multiple matches, a mismatch or an open draft require operator review. Never resubmit, manually complete, reset the bag or remove the record to bypass uncertainty. A confirmed order can be reconciled into a local receipt. Ambiguous records stay blocked.
- **Release verification** included IAM checks and two drain samples. Local manual browser acceptance was waived, not run. The historical usage purge and distributed writer coordination remain deferred.
- **For rollback** follow [deployment](DEPLOYMENT.md). Record the serving baseline again. Use an immutable image digest and a new no-traffic revision without config flags. Exclude scripts/cloud-run.yaml. Rollback traffic target at review time is talla-api-stage2-4628465 at 100 percent. Restore the captured Vercel deployment. Drain and resolve erasure intents first because Stage 2 does not enforce them. Preserve the data store and all quota and order records. Review any saved data that becomes inaccessible through the old interface.

## Pitch evidence

Talla streams enabled call inputs without recording raw calls. Temporary media expires after 15 minutes by default. Only an explicit save persists a generated image behind user-level authorization. People control their preferences, saved looks and deletion. The Director composes outfits independently while Python checks every constraint. A failed swap keeps the valid outfit and prompts a conversation. Checkout requires a fresh user-approved quote for an unpaid development-store order. Uncertain outcomes go to operator review without blind retries. Provider retention and traffic-dependent cleanup remain important limits.
