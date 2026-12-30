# Talla competition deployment

## Controlled release preflight on 30 December 2026

Cloud Run talla-api-stage3-8adfec8d serves 100 percent in me-central1. The production image is me-central1-docker.pkg.dev/gen-lang-client-0670783460/talla-backend/talla-api@sha256:8adfec8d11830c1bf0edfc6609b8588626d3030dff56f6f9f10943506937b6a0. Policy Troubleshooter is enabled. IAM remediation and hosted checks passed. The staging YAML was excluded. See [production evidence](STAGE3_RELEASE.md). The table records the prior targets.

| Rollback item | Verified baseline |
|---|---|
| Prior GitHub master | 46284653440943eb45c19171264dc6cc9f474d7e |
| Cloud Run | talla-api-stage2-4628465, 100 percent |
| Image | me-central1-docker.pkg.dev/gen-lang-client-0670783460/talla-backend/talla-api@sha256:cc5556e14892e1d5254fb73a19a11a5f37dd1934f3f0bef45c478c948d2417e0 |
| API origin | https://talla-api-101321782652.me-central1.run.app |
| Vercel | https://talla-woad.vercel.app served dpl_DjEkxTi1e77BMqREMC1UcZzH5nCZ in its build assets, matching the GitHub commit status |

No rollback is needed now. For a future rollback first drain writes, reconcile pending orders and resolve all tallaErasing intents. Stage 2 does not enforce them. Preserve persistent data, quotas, account deletions and transaction history. From the authenticated and linked Talla Vercel project and Cloud CLI, after confirming these are still the correct prior targets, use:

```powershell
vercel rollback dpl_DjEkxTi1e77BMqREMC1UcZzH5nCZ
gcloud.cmd run services update-traffic talla-api --project=gen-lang-client-0670783460 --region=me-central1 --to-revisions=talla-api-stage2-4628465=100
```

Verify the active frontend ID, revision, health, denied access, authenticated synthetic reads and mapping integrity. Restore affected original IAM bindings only as described in the release review. Never roll back completed deletions.

## Historical rollback baseline verified 30 December 2026

Read-only Cloud Run inspection confirmed talla-api-stage2-4628465 at 100% in me-central1. This was the pre-cutover baseline. The Stage 3 record above takes precedence over historical deployment examples, including prior quota tables. See [release evidence, IAM change set and rollback](STAGE3_RELEASE.md). The older commands below are historical. Do not apply the staging YAML, restore old environment values or promote a previous release from these examples.

Before cutover, refresh the snapshot of the current traffic, image digest, service and revision configuration, secret references and Vercel deployment ID in the operator workspace. Confirm a single serving revision, drain calls, pending submissions and erasures, then stage an image-only revision with no traffic. Compare configuration excluding revision identity and image, especially quota, auth, origins, secret versions, scaling and payment flags. Test health and denied access without model calls. Shift traffic once, then promote the matching frontend. Avoid simultaneous writers. Roll back the frontend and traffic to the captured baseline only after checking for incomplete Stage 3 erasures. Rollback does not undo data deletion.

## Historical Stage 1 deployment on 29 December 2026

Cloud Run service `talla-api` in `me-central1` served 100% of traffic on `talla-api-stage1-8bbee014`. The previous serving revision was `talla-api-sweater029`. After excluding the image, the revision specs were identical. Scaling and billing annotations matched.

- Artifact Registry image index `me-central1-docker.pkg.dev/gen-lang-client-0670783460/talla-backend/talla-api@sha256:8bbee014e79c32fd4e9bb3fd498c4869e85cc077b5b510bd03d112d7042ab009`
- Cloud Run Linux amd64 manifest `sha256:3b8c8895d228f4f1bec18bf4e727baf8a48e94e6c514260bed14a1ae5eb7cb49`
- All 25 runtime files matched the tested local image. Only catalogue and source JSON ship. Evaluation fixtures stay outside the image.
- The production health endpoint returned 200. Missing and invalid tokens returned 401. A temporary guest read all 59 matching products through the production API and was removed. The Vercel origin passed CORS. No AI request, order or Shopify mapping change was needed.

The release used the following commands with the recorded image and revision names. Do not repeat an existing revision suffix.

```powershell
docker tag sha256:8bbee014e79c32fd4e9bb3fd498c4869e85cc077b5b510bd03d112d7042ab009 me-central1-docker.pkg.dev/gen-lang-client-0670783460/talla-backend/talla-api:stage1-8bbee014
docker push me-central1-docker.pkg.dev/gen-lang-client-0670783460/talla-backend/talla-api:stage1-8bbee014
gcloud.cmd run deploy talla-api --region me-central1 --project gen-lang-client-0670783460 --image me-central1-docker.pkg.dev/gen-lang-client-0670783460/talla-backend/talla-api@sha256:8bbee014e79c32fd4e9bb3fd498c4869e85cc077b5b510bd03d112d7042ab009 --revision-suffix stage1-8bbee014 --no-traffic --quiet
# Check configuration parity and image digest before routing traffic.
gcloud.cmd run services update-traffic talla-api --region me-central1 --project gen-lang-client-0670783460 --to-revisions talla-api-stage1-8bbee014=100 --quiet
```

For traffic rollback, run the following command and repeat the health and authentication checks. No mapping rollback is needed for this release.

```powershell
gcloud.cmd run services update-traffic talla-api --region me-central1 --project gen-lang-client-0670783460 --to-revisions talla-api-sweater029=100
```

## Judge access on 29 December 2026

Use https://talla-woad.vercel.app. Judges accept privacy terms on the sign-in or registration form and proceed directly to Studio. The judge release uses TALLA_REQUIRE_VERIFIED_EMAIL=false and the limits from section C. The shared budget is available to every signed-in user. The staging YAML intentionally keeps AI disabled. No automatic paid health tests.

After judging, disable paid operations and restore the email check with:

~~~powershell
gcloud.cmd run services update talla-api --project=gen-lang-client-0670783460 --region=me-central1 --update-env-vars="TALLA_REQUIRE_VERIFIED_EMAIL=true,TALLA_CALL_GLOBAL=0,TALLA_TRYON_GLOBAL=0,TALLA_DIRECTOR_GLOBAL=0"
~~~

## Production origin on 29 December 2026

Cloud Run revision **talla-api-00002-blk** serves 100% of traffic. Firebase authorized domains includes talla-woad.vercel.app. CORS and WSS accept https://talla-woad.vercel.app and rejected the unrelated test origin. All three global AI allowances remain zero. The subsequent Vercel rebuild restored the API origin and registration. Verify signed-in access after deployment.

## Initial release on 28 December 2026

Approvals A and B completed. C remains disabled. Cloud Run revision **talla-api-00001-kz7** served 100% of traffic at https://talla-api-101321782652.me-central1.run.app with all three global AI limits verified at zero. This initial revision and the staging YAML use https://pending.invalid. Restore the production origin on any full redeploy.

- Image tag competition-20261228-1798490594472, digest sha256:c1f88925fac2c68de2f06c80500c4cb8905d76ecddac6a3198c8d8c4144a35f7. Docker Desktop could not traverse an inaccessible .feasibility test directory. The successful local build used a temporary directory containing only the files allowed by .dockerignore.
- Hosted health returned ok. Missing and invalid tokens returned 401. WSS rejected an unrelated origin with 403 and an invalid authentication frame with 1008. Valid-user sign-in remains a browser check. Bucket listing and Firestore verification used the authenticated operator identity. Runtime data access still needs a signed-in check.
- The approved sync used a short-lived gcloud credential in memory because local ADC was absent. Firestore readback confirmed 30 products and 98 distinct variants with matching SKUs and catalogue versions. No Shopify products or orders were created. The hosted service uses ADC.
- Import the seven variables from the locally generated, Git-ignored apps/web/.env.vercel.local into Vercel Production. The instructions below document the release and future redeployments. Do not repeat the mapping sync for frontend setup.

## Infrastructure

Project **Talla** (`gen-lang-client-0670783460`, number 101321782652) has billing enabled. Region **me-central1** (Doha). The service uses the existing project and dedicated runtime identity.

| Resource | Verified configuration |
|---|---|
| Firestore | (default), Native, me-central1. Deployed rules deny all client reads and writes |
| Cloud Storage | gs://talla-private-assets in me-central1, public access prevention enforced |
| Runtime | talla-backend@gen-lang-client-0670783460.iam.gserviceaccount.com, enabled |
| Docker | me-central1-docker.pkg.dev/gen-lang-client-0670783460/talla-backend, empty |
| Secret Manager | talla-gemini-api-key, talla-shopify-client-id, talla-shopify-client-secret, version 1 enabled for each. No values read |
| Firebase | Talla Web, email/password enabled, anonymous off, signup enabled |
| APIs | Run, Artifact Registry, Firestore, Storage, Firebase, Identity Toolkit, Secret Manager and Generative Language enabled |

The deployer passed project permission checks for image upload, service creation, IAM policy update and actAs. Runtime roles include datastore.user, firebase.admin, storage.objectUser and secretmanager.secretAccessor. Firebase Admin and project-wide object and secret access are broader than necessary. Narrow them separately after validating revocation checks. No IAM changes made. Actual ADC access, organizational restrictions and provider credentials remain untested.

## Release gates

- Use Docker Desktop's Linux engine for local builds. Do not create resources or enable APIs.
- The two runtime catalogue files cover 59 products and 245 sandbox variants. The image fingerprint and offline variant checks pass. The older decision specifies 20 authorized products, the catalogue endpoint reports zero authorized and the first-image set is marked internal use. Confirm competition display, retrieval, editing and Gemini media processing permissions before exposing the collection. A hash verifies integrity only.
- The hosted store path `shopifyStores/talla-hid6hxqs.myshopify.com/products` initially returned zero mappings and is now populated. The image ships the SKU plan generator and mapping reader. Actual variant IDs and inventory come from the approved development store via Firestore. Do not copy emulator state. Verify the domain, location and pinned API version in scripts/cloud-run.yaml before any future separately approved sync.
- Current wardrobe support is conversational. Save Look downloads a preview. The profile wardrobe editor and saved-look library are placeholders. Session photos, previews, sockets and tickets are ephemeral and can disappear on scale-down or revision replacement. Profiles, shopping state and usage persist in Firestore. Only cleaned catalogue images are cached in GCS. Clients poll active preview jobs to keep requests running under request-based CPU. A disconnected browser can interrupt generation.
- The [Cloud Run memory range](https://cloud.google.com/run/docs/configuring/services/memory-limits) allows 1 GiB at 1 CPU. One worker and eight concurrent HTTP requests leave room for REST during WSS. Only one Live call is allowed. Peak memory for large photos plus ADK has not been load-tested. Avoid overlapping deployments during calls.

## Approval A - build, push and deploy

PowerShell from the monorepo root. Review [runtime settings](../scripts/cloud-run.yaml) first. The initial release sets all global AI counts to zero and uses a reserved non-routable browser origin. It uses real provider adapters. Public Cloud Run invocation allows the browser to reach FastAPI, which verifies Firebase credentials. CORS is not an access control for non-browser clients. No GPU, worker service, VM, Cloud Build or minimum instance. Docker context excludes credentials, local media, tests and development output.

```powershell
$ErrorActionPreference = 'Stop'
$p = 'gen-lang-client-0670783460'
$r = 'me-central1'
$service = 'talla-api'
$repo = "me-central1-docker.pkg.dev/$p/talla-backend"
$sa = "talla-backend@$p.iam.gserviceaccount.com"
$image = "$repo/talla-api:competition-$(Get-Date -Format yyyyMMddHHmmss)"
$api = 'https://talla-api-101321782652.me-central1.run.app'
$secrets = 'GEMINI_API_KEY=talla-gemini-api-key:1,SHOPIFY_CLIENT_ID=talla-shopify-client-id:1,SHOPIFY_CLIENT_SECRET=talla-shopify-client-secret:1'
docker build --platform linux/amd64 -t $image .
if ($LASTEXITCODE) { throw 'Build failed' }
gcloud.cmd auth configure-docker me-central1-docker.pkg.dev --quiet
if ($LASTEXITCODE) { throw 'Docker helper setup failed' }
docker push $image
if ($LASTEXITCODE) { throw 'Push failed' }
gcloud.cmd run deploy $service --project=$p --region=$r --image=$image --service-account=$sa `
  --cpu=1 --memory=1Gi --min=0 --max=1 --min-instances=0 --max-instances=1 `
  --concurrency=8 --cpu-throttling --timeout=3600 --port=8080 --allow-unauthenticated `
  --env-vars-file=scripts/cloud-run.yaml --set-secrets=$secrets
if ($LASTEXITCODE) { throw 'Deployment failed' }
gcloud.cmd run services describe $service --project=$p --region=$r --format="yaml(status.url,status.address,status.latestReadyRevisionName,metadata.annotations.'run.googleapis.com/urls')"
```

The [deterministic hostname](https://cloud.google.com/run/docs/triggering/https-request) above was verified against the service. An alternate generated alias can fail TrustedHost. If necessary change TALLA_API_ORIGIN to the confirmed origin with the update command below. Save the image digest and ready revision. Reapplying the full YAML resets AI and origin to staging values.

### Essential smoke checks

```powershell
if ((Invoke-RestMethod "$api/health").status -ne 'ok') { throw 'Health failed' }
foreach ($headers in @(@{}, @{Authorization='Bearer invalid'})) {
  try { Invoke-RestMethod "$api/v1/me" -Headers $headers | Out-Null; throw 'Unexpected access' }
  catch { if ([int]$_.Exception.Response.StatusCode -ne 401) { throw } }
}
```

With a signed-in test browser verify /v1/me returns only that UID. Check reload, privacy acceptance, sign-out and denied cross-account access. Never print tokens. Wrong-origin sockets must fail before authentication. Skip paid calls, previews and orders.

## Approval B - map the sandbox once

Only with separate permission for Shopify reads and Firestore writes. Use an isolated local shell with existing user ADC, a clean production environment and matching local Shopify credentials. No service account keys. Confirm the target is still empty first. The hosted sync aborts before writing if any SKU is unmatched. Replacing existing mappings requires another review.

```powershell
$env:APP_ENV='production'
$env:FIREBASE_PROJECT_ID='gen-lang-client-0670783460'
$env:PYTHONPATH='apps/api'
.venv\Scripts\python.exe -m talla.shop_catalog --map
if ($LASTEXITCODE) { throw 'Mapping failed' }
```

Expect 30 verified product documents covering 98 variants. No product creation or orders. If local ADC or credentials are unavailable, hold sync. Never expose the secrets to Vercel.

## Vercel and Firebase

Import the existing GitHub monorepo with Next.js root **apps/web**. Set these production build variables and rebuild. Copy the public apiKey directly from Firebase project settings for Talla Web. Do not use the Gemini key.

```dotenv
NEXT_PUBLIC_TALLA_AUTH_MODE=production
NEXT_PUBLIC_TALLA_ACCESS_MODE=authenticated
NEXT_PUBLIC_TALLA_API_ORIGIN=https://talla-api-101321782652.me-central1.run.app
NEXT_PUBLIC_FIREBASE_PROJECT_ID=gen-lang-client-0670783460
NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN=gen-lang-client-0670783460.firebaseapp.com
NEXT_PUBLIC_FIREBASE_APP_ID=1:101321782652:web:eed6d811e7b3b9f44f60f9
NEXT_PUBLIC_FIREBASE_API_KEY=<Talla Web public apiKey>
```

Confirmed socket URL is `wss://talla-api-101321782652.me-central1.run.app/v1/sessions/{sid}/live`. The client derives it from HTTPS. Pass a fresh ID token, consent and one-use ticket in the first frame. No query credentials.

Firebase Authentication authorizes the production hostname, localhost and the two default project domains. Add only the stable Vercel production hostname without scheme or path under Authentication > Settings > Authorized domains. Review unused hosts separately. Set the same exact HTTPS origin for CORS and WSS, without trailing slash, port or preview wildcard. Reuse the variables from A.

```powershell
$web = Read-Host 'Stable lowercase Vercel hostname only'
if ($web -notmatch '^[a-z0-9-]+(\.[a-z0-9-]+)+$') { throw 'Invalid hostname' }
gcloud.cmd run services update $service --project=$p --region=$r --update-env-vars="TALLA_WEB_ORIGIN=https://$web,TALLA_API_ORIGIN=$api"
```

Authenticated mode accepts active Firebase identities and offers Firebase email signup. The judge frontend omits verification emails. Restore verification UI before requiring verified email for new users again. Private mode requires setting TALLA_ACCESS_MODE and NEXT_PUBLIC_TALLA_ACCESS_MODE to private, setting TALLA_APPROVED_UIDS to comma-separated exact password UIDs on the backend, and disabling Firebase Authentication > Settings > User actions > Enable create and Enable delete. Verify provider-level blocking before switching. For removal disable the account and remove its UID. Revocation is checked on private requests, at handshake and every minute during calls. Privacy acceptance is a versioned per-user browser receipt. Server media consent is separate.

## Approval C - enable paid operations

Only after separate spending and media approval. No automatic model tests. Proposed limits reset at UTC midnight.

| Operation | Per user | All users |
|---|---:|---:|
| Live | TALLA_CALL_USER=3 | TALLA_CALL_GLOBAL=20 |
| Virtual try-on including retries | TALLA_TRYON_USER=3 | TALLA_TRYON_GLOBAL=20 |
| Director selections including voice tools | TALLA_DIRECTOR_USER=15 | TALLA_DIRECTOR_GLOBAL=100 |

TALLA_CONCURRENT_CALLS=1 and TALLA_CALL_SECONDS=600. Hosted Firestore transactions reserve before dispatch, including failed attempts. Daily aiUsage documents store hashed account and request keys. The shared live lease survives midnight and expires after the duration plus 30 seconds on a crash. Tickets are single-use. HTTP retries must reuse Idempotency-Key. New keys count as new requests. One regeneration per photo and look revision. Counters are not dollar caps. No automatic usage-document deletion is configured.

```powershell
gcloud.cmd run services update $service --project=$p --region=$r --update-env-vars="TALLA_CALL_GLOBAL=20,TALLA_TRYON_GLOBAL=20,TALLA_DIRECTOR_GLOBAL=100"
```

### Cost estimate in USD

Local Docker build avoids hosted build charges. Allow roughly $0.10 per stored GB-month before [Artifact Registry allowances](https://cloud.google.com/artifact-registry/pricing). For [Cloud Run](https://cloud.google.com/run/pricing), using illustrative active CPU and memory rates of $0.000024 and $0.0000025 per second, 200 minutes costs about $0.32 before allowances. Budget $0.50 for that compute pending the Doha SKU. Idle minimum is zero. Add startup, other HTTP time, storage, operations, logging and egress. Public traffic is not capped by AI quotas.

At [Gemini list rates](https://ai.google.dev/gemini-api/docs/pricing), 200 continuous audio/video minutes at roughly $0.005 + $0.015 + $0.018 per minute give $7.60. Twenty 1K outputs add $0.672. Inputs, thinking, context, text and Director usage are extra. Plan roughly $10?15 per full competition day at these assumptions. Actual bills may exceed this. No AI charges from the proposed smoke checks.

## Historical rollback examples

Record the prior healthy revision before any update. Restore its traffic only if its access policy, allowances and credentials are still acceptable. For the first release or emergency disable new AI dispatches and restrict ingress. Active sockets may continue until expiry. No data or images are deleted.

```powershell
gcloud.cmd run revisions list --service=$service --project=$p --region=$r
$prior = Read-Host 'Known good revision'
gcloud.cmd run services update-traffic $service --project=$p --region=$r --to-revisions="${prior}=100"
# Alternative emergency restriction
gcloud.cmd run services update $service --project=$p --region=$r --ingress=internal --update-env-vars="TALLA_CALL_GLOBAL=0,TALLA_TRYON_GLOBAL=0,TALLA_DIRECTOR_GLOBAL=0"
```

Recheck health and authorization after restoring public access. Traffic rollback does not restore Firebase settings, mappings, usage or IAM. Restore the matching Vercel build and Firebase registration policy separately.

## Local emulator

Leave public production variables unset. Start scripts/local-firebase.ps1 and open http://127.0.0.1:4000/auth for demo-talla. In Authentication add an email/password user and copy the UID. In the API PowerShell window set these before the usual local launch. Restart the API after any UID change. The API reads process variables directly.

```powershell
$env:APP_ENV='development'
$env:TALLA_APPROVED_UIDS='paste-emulator-uid-here'
```

Use http://127.0.0.1:3014 with the personal Studio launcher. Auth runs on 9099, Firestore on 8086 and the API on 8015. Never use real passwords in emulators. The emulator UI is for local administration only. Old anonymous sessions need a new sign-in. No data migration is automatic.
