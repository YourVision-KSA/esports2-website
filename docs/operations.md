# Operations — Setup, Deploy, Runbooks, End of Life

Principle: no idle cost. Develop locally; cloud exists only from ~5 days before the vote opens
until archive + retention end. **Resources are NOT torn down between phases** — the DB holds
registrations and brackets continuously from first deploy.

## Environments

| Env | Where | Notes |
|---|---|---|
| local | each developer: Python venv + local PostgreSQL 16 + `npm run dev` | `.env` file, DEBUG=on, Turnstile test keys |
| production | Cloud Run + Cloud SQL, me-central2 | created per checklist below |
| staging | second Cloud Run service `esports-staging`, separate database **on the same Cloud SQL instance** | used for the launch rehearsals; deleted after registration opens |

## GCP setup checklist (run ~Oct 29, ≥4 days before vote opens)

1. Create the GCP account on the **$300/90-day free trial** (billing account owner —
   DEC-05). Create project `esports2-prod`, region `me-central2`.
2. Enable APIs: Run, Cloud SQL Admin, Artifact Registry, Secret Manager, Cloud Scheduler,
   Cloud Build (or deploy from GitHub Actions with a service-account key/WIF).
3. **Cloud SQL**: PostgreSQL 16, smallest shared-core tier, me-central2, private IP +
   Cloud SQL connector; **automated backups ON + point-in-time recovery ON** from creation.
   Note the tier's max_connections → set Cloud Run max-instances so
   `instances × (CONN_MAX_AGE pool per instance, ~5) ≤ 60%` of it.
4. **Secret Manager**: `SECRET_KEY`, `DATABASE_URL`, `SIGNALS_SALT`, `TURNSTILE_SECRET`,
   `INTERNAL_TOKEN`, `CF_ORIGIN_TOKEN`, `SMTP_*`. Never in the image or repo.
   Production **refuses to start** (esports/settings/production.py) unless `SECRET_KEY`,
   `SIGNALS_SALT`, `TURNSTILE_SECRET`, `TURNSTILE_SITE_KEY` (real keys, not Cloudflare test
   keys), `INTERNAL_TOKEN`, `SITE_BASE_URL` (the public `https://` origin) and
   `CF_ORIGIN_TOKEN` are set, and `TURNSTILE_ENABLED` is not False. A service that is
   knowingly not behind Cloudflare (staging) sets `ALLOW_NO_ORIGIN_SHIELD=True` instead of
   `CF_ORIGIN_TOKEN`. Since the 2026-12-15 review it also refuses weak secrets:
   `SECRET_KEY`, `SIGNALS_SALT`, `INTERNAL_TOKEN` and `CF_ORIGIN_TOKEN` (when set) must be
   at least 32 characters after trimming and must not be `build-only` or start with
   `dev-only-`; the two Turnstile values must not be those placeholders; and `SITE_BASE_URL`
   must be `https://` + a real dotted host, with no path, query or credentials (a trailing
   `/` is fine). Generate each secret with
   `python -c "import secrets; print(secrets.token_urlsafe(48))"`. The Docker image build
   needs none of these: its collectstatic step generates a random throwaway value of its
   own (Dockerfile), so there is no public value that production would accept.
5. **Artifact Registry** (me-central2) + first image push.
6. **Cloud Run** service `esports`: min-instances 0 (raised for windows, below), max-instances
   per the connection math (likely 3–5), concurrency 40, CPU 1 / 512 MB, startup probe on
   `/healthz`.
7. Run migrations as a Cloud Run **job** (same image, `python manage.py migrate`) — not at
   container boot.
8. `createsuperuser` and TOTP enrollment run **interactively from a staff laptop** against
   the production database through the Cloud SQL Auth Proxy — **not** as a Cloud Run job.
   Start the proxy (`cloud-sql-proxy <project>:me-central2:esports-db --port 5433`) and, in
   that terminal session only, point `DATABASE_URL` at it —
   `export DATABASE_URL=postgres://<user>:<password>@127.0.0.1:5433/<database>` — otherwise
   the commands run against your LOCAL database and production still has no admin (the
   `database-url` secret's value does not work from a laptop: it addresses the instance
   the way Cloud Run reaches it). Close the terminal afterwards. Why not a job:
   `enroll_totp <username>` shows the otpauth:// URL, which contains the permanent TOTP
   secret, and a job's stdout is kept in Cloud Logging. The command refuses to print the
   URL to anything but a terminal (or `--url-file PATH`, a new 0600 file — delete it after
   scanning; the command creates the file before it touches the device, so a path that
   cannot be written changes nothing). Enrollment is required because OTPAdminSite refuses login without a confirmed
   device. Then `python manage.py setup_roles` (groups referee/door/supervisor with their narrow
   permissions — **re-run it after every upgrade**, it replaces the groups' permissions)
   and create the staff users (roster: DEC-11). Rotate a compromised device with
   `enroll_totp <username> --replace`. **If a secret was ever logged** (an older runbook
   ran this as a job): first rotate every device enrolled that way with `--replace` —
   rotation is what makes the leaked secret useless; then remove the entries (Cloud Logging
   cannot delete single entries: `gcloud logging logs delete <log name>` deletes a whole
   log, so export anything else you need from it first) and check who had log-viewer access.
9. **Cloud Scheduler**: `outbox-tick` every 5 min → POST `<service URL>/internal/outbox/`
   with the header **`X-Internal-Token: <internal-token secret value>`** (core/views.py
   rejects the tick with 403 without it; the endpoint is exempt from the origin shield, so
   the scheduler may call the `*.run.app` URL directly). `vote_report` has no HTTP
   endpoint: create a Cloud Run **job** (same image) running
   `python manage.py vote_report` and schedule that job twice daily during the vote window.
   Likewise a one-off job `python manage.py strip_vote_signals` 14 days after the vote
   closes (it refuses earlier) — the privacy notice promises this.
10. Domain mapping or a Cloudflare-proxied CNAME to the Cloud Run URL.

### Creating a supervisor account (read-only colleague)

`createsuperuser` is **not** the way: it makes a full admin. A supervisor is an ordinary
staff user in the `supervisor` group. From a staff laptop, same setup as step 8 above
(Cloud SQL Auth Proxy, `DATABASE_URL` pointing at it in that terminal only):

1. `python manage.py setup_roles` — creates or refreshes the groups; safe to re-run.
2. Sign in to `/staff/` as an admin, open **Users → Add user**, enter a username and a
   strong password, **Save**. On the next page tick **Staff status** (without it the user
   cannot sign in to the admin), leave **Superuser status** unticked, choose group
   **supervisor** and save. Do not add any other group or permission.
3. `python manage.py enroll_totp <username>` in an interactive terminal (or `--url-file
   PATH`, then delete the file). The admin refuses a login without a confirmed device. Give
   the otpauth:// URL (or the key) to the colleague privately, not in chat history that is
   kept; give the password through a different channel.
4. Check once: sign in as the new user at `/staff/`. The menu shows Games, Players,
   Registrations, Ballots, Invitations, Matches and Audit logs; there is no Users, Groups,
   Site config or Outbox; pages carry no phone, email or link; the list pages have no
   action menu.
5. Remove access: untick **Active** on the user (the account and the audit trail stay).
   Re-run `setup_roles` after every upgrade, as for the other groups.

A supervisor sees names, gamer tags, organisation, game, status and timestamps. If the
owner wants a colleague to see contact details, that colleague needs to be an admin — there
is deliberately no middle role.

## Cloudflare checklist

1. Domain on Cloudflare (final domain BEFORE the vote opens — DEC-04), DNS proxied, Full
   (strict) TLS. SSL/TLS → Edge Certificates: **Always Use HTTPS** on, and **Minimum TLS
   Version 1.2**. (The app redirects http itself and sends HSTS, but the redirect only
   happens after a request has been made in clear text, and old TLS versions are refused
   only if the edge refuses them.)
2. **Cache rules** (order matters):
   - BYPASS: `/vote*`, `/register*`, `/attend*`, `/r/*`, `/invite/*`, `/staff*`, `/healthz`, `/internal/*`, `/beacon/*`
   - Cache 1 y immutable: `/static/*` — explicitly include `.glb .ktx2 .woff2` (not cached by default)
   - Edge TTL 10 s: `/api/bracket/*`
   - Edge TTL 60 s: `/` and other content pages (respect origin Cache-Control)
3. **Rate limiting**: POST `/vote/` 10/min/IP → managed challenge; POST `/register/*`
   5/min/IP → managed challenge; POST `/attend/` 10/min/IP → managed challenge
   (attendance badges 2026-12-09); `/staff/` login 5/min/IP → block 10 min;
   POST `/beacon/*` 6/min/IP → block (keeps the anonymous 3D counters honest).
   The app has its own limits too — they hold even if an edge rule is missing:
   registration (registration/abuse.py, `REG_*`), attendance (invitations/abuse.py,
   `ATTEND_PER_NETWORK_10MIN` + the daily ceilings `ATTEND_PHONE_ATTEMPTS_PER_DAY` and
   `ATTEND_CREATED_PER_NETWORK_DAY` (team audit 2026-12-09), all counted only for
   Turnstile-verified POSTs; per address `ATTEND_PER_EMAIL` active badges and
   `ATTEND_EMAILS_PER_ADDRESS` / `ATTEND_EMAILS_PER_ADDRESS_DAY` badge emails per 15 min
   / per day in invitations/services.py; and the per-phone DB constraint), vote bursts (`VOTE_*`),
   staff login (core/staff_login.py, `STAFF_LOGIN_*`) and the beacon
   (`BEACON_PER_NETWORK_10MIN`, per network per 10 min, in process memory → 429). The
   network limits count per client network: the address for IPv4, the /64 for IPv6
   (`ATTEND_PHONE_ATTEMPTS_PER_DAY` counts per phone and the badge-email caps per address).
   The `/attend/` and beacon counters live in each process's memory, so with several
   workers and instances they are best-effort ceilings, not exact ones, and they restart
   with the process; the per-address email caps and the registration limits are counted
   in the database and are exact.
   Note: the POST `/register/*` and `/attend/` edge rules also count the whole campus
   NAT as one IP; use **managed challenge** (as above), never block, for those rules.
4. **Turnstile**: create one widget covering the domain; site key → env `TURNSTILE_SITE_KEY`,
   secret → Secret Manager. Both the vote and the registration form use it.
5. **Origin shield** (security review 2026-10-22, M1): generate a secret (`openssl rand -hex 32`)
   → Transform Rule (Modify Request Header) adding `X-Origin-Token: <value>` to **all** proxied
   requests → store the same value as Secret Manager secret `cf-origin-token`, set it on the
   service as `CF_ORIGIN_TOKEN`, and add it as GitHub Actions secret `CF_ORIGIN_TOKEN` (the
   deploy smoke test sends it). From then on direct hits on the `*.run.app` URL get 403
   (core/middleware.py) — except `/healthz` and `/internal/` — and CF-Connecting-IP becomes
   trustworthy for the vote's per-IP limits. The app trusts CF-Connecting-IP and
   X-Client-ASN only on requests that carry this token (core/security.py).
5b. **ASN header** (security assessment 2026-11-19, YV-39): Transform Rule (Modify Request
   Header) → **Set** (not Add) `X-Client-ASN` to the dynamic value `ip.src.asnum` on all
   proxied requests. "Set" overwrites whatever a client sent. Without this rule the
   vote's datacenter hold (voting/asns.py) never fires and the ASN column stays empty; a
   client-sent X-Client-ASN is ignored unless the request also carries the origin token.
6. **Security headers** (Response Header Transform Rule) — set
   `Content-Security-Policy: default-src 'self'; script-src 'self' 'wasm-unsafe-eval' https://challenges.cloudflare.com; frame-src https://challenges.cloudflare.com; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self' blob:; worker-src 'self' blob:; base-uri 'none'; form-action 'self'; frame-ancestors 'none'`.
   All site scripts are external files, so `script-src 'self'` holds; `'unsafe-inline'` styles
   are required by the current templates; Turnstile needs the two cloudflare.com entries.
   The 3D hero needs the rest: `'wasm-unsafe-eval'` because the meshopt decoder that unpacks
   the model is WebAssembly (it permits compiling WebAssembly only, not `eval()`),
   `worker-src blob:` for the decoder's worker, and `blob:` in `img-src` and `connect-src`
   because the model's embedded textures are handed to the browser as `blob:` URLs. Without
   them the scene fails and every visitor silently gets the poster — after changing the rule,
   open the home page with the browser console open and check there are no CSP errors.
   The app sends the same policy itself (core/middleware.py `SecurityHeadersMiddleware`,
   production only, first in the middleware list so redirects and 403s carry it too) unless
   the response already carries one, so a missing edge rule is not a gap. **Keep the two
   identical** — a test compares this line with the app's policy.
   The app also sends a `Permissions-Policy` header (same middleware, same rules; review
   2026-12-15): the camera on our own origin only (the door scanner at `/staff/checkin/`) and
   every other powerful feature (microphone, geolocation, payment, USB, sensors, …) off.
   No edge rule is needed; if one is added, keep `camera=(self)` or the scanner stops.
7. Verify with `curl -I`: `cf-cache-status: HIT` on static + content pages, `BYPASS`/`DYNAMIC`
   on forms; **no `Set-Cookie` on cached responses**; a request to the `*.run.app` URL
   (not via the domain) returns 403.
8. Residency note: Cloudflare terminates TLS and proxies form submissions → it is a data
   processor. Acceptable under the current assumption; if strict localization is confirmed,
   move the BYPASS (personal-data) routes to a direct in-region path and keep Cloudflare for
   static only.

## Deploy pipeline

`.github/workflows/deploy.yml` — runs when **CI succeeds on `main`** (or manually: Actions →
Deploy → *Run workflow* → staging/production):

checkout the commit CI tested → keyless auth (Workload Identity Federation) → build image →
push to Artifact Registry → `gcloud run jobs update/execute <service>-migrate` (migrations as a
job, never at boot) → `gcloud run deploy <service> --image …` (only the image changes) → smoke
test `/healthz` and `/` → on failure the job summary prints the exact rollback command:

```
gcloud run services update-traffic esports --region me-central2 --to-revisions PREV=100
```

The workflow is **dormant until `GCP_PROJECT_ID` is set** (all jobs skipped). Rehearse one
rollback on staging before the vote opens.

### Deploy setup (one time, after DEC-05 — ~30 min)

Variables used below: `P=esports2-prod`, `R=me-central2`, `ORG=YourVision-KSA`,
`REPO=esports2-website`, `N=$(gcloud projects describe $P --format='value(projectNumber)')`.

1. **Artifact Registry**: `gcloud artifacts repositories create esports --repository-format=docker --location=$R`
2. **Service accounts**
   - runtime: `gcloud iam service-accounts create esports-run` → roles `roles/cloudsql.client`,
     `roles/secretmanager.secretAccessor`
   - deployer: `gcloud iam service-accounts create esports-deploy` → roles `roles/run.admin`,
     `roles/artifactregistry.writer`, and `roles/iam.serviceAccountUser` **on esports-run only**
3. **Secrets** (Secret Manager): `secret-key`, `database-url`, `signals-salt`, `turnstile-secret`,
   `internal-token`, `cf-origin-token`, `email-host-password` — generated once, never in the
   repo or image. `cf-origin-token` is the origin-shield value (Cloudflare checklist step 5);
   step 4 below mounts it, so the first deploy fails if the secret does not exist yet.
4. **Service** (first deploy by hand, from any built image; later deploys only swap the image):
   ```
   gcloud run deploy esports --region $R --image $R-docker.pkg.dev/$P/esports/web:<sha> \
     --service-account esports-run@$P.iam.gserviceaccount.com \
     --add-cloudsql-instances $P:$R:esports-db \
     --set-secrets SECRET_KEY=secret-key:latest,DATABASE_URL=database-url:latest,SIGNALS_SALT=signals-salt:latest,TURNSTILE_SECRET=turnstile-secret:latest,INTERNAL_TOKEN=internal-token:latest,CF_ORIGIN_TOKEN=cf-origin-token:latest,EMAIL_HOST_PASSWORD=email-host-password:latest \
     --set-env-vars ALLOWED_HOSTS=<domain>,<service>.run.app,CSRF_TRUSTED_ORIGINS=https://<domain>,SITE_BASE_URL=https://<domain>,TURNSTILE_SITE_KEY=<key>,EMAIL_HOST=<smtp>,EMAIL_HOST_USER=<user>,DEFAULT_FROM_EMAIL=<from> \
     --min-instances 0 --max-instances 4 --concurrency 40 --cpu 1 --memory 512Mi --allow-unauthenticated
   ```
   `ALLOWED_HOSTS` **must include the `*.run.app` host** or the smoke test gets 400. Add the
   startup probe on `/healthz` (console → Edit → Container → Health checks).
5. **Migration job** (same image, same secrets/SQL/SA as the service):
   `gcloud run jobs create esports-migrate --region $R --image <same> --command python --args manage.py,migrate,--noinput`
   + the same `--service-account`, `--set-cloudsql-instances`, `--set-secrets`, `--set-env-vars`.
6. **Workload Identity Federation** (keyless GitHub → GCP):
   ```
   gcloud iam workload-identity-pools create github --location=global
   gcloud iam workload-identity-pools providers create-oidc github-oidc --location=global \
     --workload-identity-pool=github --issuer-uri=https://token.actions.githubusercontent.com \
     --attribute-mapping=google.subject=assertion.sub,attribute.repository=assertion.repository,attribute.ref=assertion.ref,attribute.environment=assertion.environment \
     --attribute-condition="assertion.repository=='$ORG/$REPO' && assertion.ref=='refs/heads/main' && assertion.environment=='production'"
   gcloud iam service-accounts add-iam-policy-binding esports-deploy@$P.iam.gserviceaccount.com \
     --role=roles/iam.workloadIdentityUser \
     --member="principalSet://iam.googleapis.com/projects/$N/locations/global/workloadIdentityPools/github/attribute.repository/$ORG/$REPO"
   ```
7. **GitHub** (repo → Settings → Secrets and variables → Actions → *Variables*):
   `GCP_PROJECT_ID=$P` · `GCP_WIF_PROVIDER=projects/$N/locations/global/workloadIdentityPools/github/providers/github-oidc`
   · `GCP_DEPLOY_SA=esports-deploy@$P.iam.gserviceaccount.com`.
   Secrets: `CF_ORIGIN_TOKEN` (same value as the origin shield, Cloudflare checklist step 5).
   Environments → create `production` **with required reviewers** (the manual approval gate is
   NOT optional — without it a `workflow_dispatch` ships to production unreviewed; security
   review 2026-10-22, M2) and `staging`. The WIF condition above is the second half of that
   control: tokens are only issued to workflows running on `main` **and** in the
   `production` environment, so a run that skipped the approval gate (a different
   environment, or none) gets no credentials.

   **What the production approval gate depends on** (GitHub settings, not code — check each
   one in the UI after setup and again before the vote opens):
   - a **ruleset on `main`** (Settings → Rules → Rulesets): require a pull request, require
     the CI status check, block force pushes and deletion — so nothing reaches the branch
     the workflow trusts without review;
   - a **deployment branch policy on both environments** (`production` and `staging` →
     *Deployment branches and tags* → selected branches: `main` only), so a workflow run
     from any other branch cannot even start a job in them;
   - **`assertion.environment=='production'`** in the Workload Identity condition (above).
   The `github.ref == 'refs/heads/main'` check inside `deploy.yml` is NOT one of these
   controls: it lives in the file, and a run uses the copy of the file on the branch it was
   started from, so a branch carrying an older copy without that line bypasses it.
   **Stale branches that still carry the old workflow** (as of 2026-12-15, from `git fetch`:
   their `deploy.yml` lacks the main-only check) — delete them on GitHub once nothing
   needs them (open pull requests first):
   `ci/deploy-cloud-run`, `checkpoint/2026-10-22-merged`, `docs/checkpoint-2026-10-22-merged`,
   `feat/tier-beacon`, `fix/security-hardening`. Re-check with
   `git show origin/<branch>:.github/workflows/deploy.yml | grep "refs/heads/main"` — no
   output means the branch is still unguarded. The deployment branch policy and the WIF
   condition protect production even while they exist; deleting them removes the leftover risk.
8. **Staging**: repeat 4–5 as `esports-staging` / `esports-staging-migrate` against the staging
   database; deploy it with *Run workflow → staging*. **Staging gets its own everything:**
   its own secrets (separate Secret Manager entries such as `staging-secret-key`,
   `staging-signals-salt`, `staging-internal-token`, freshly generated — never the
   production values, because staging has real people typing into it and is less
   carefully watched), its own Turnstile widget, its own runtime service account
   (`esports-staging-run`, reaching only the staging secrets and the staging database),
   and its own deployer service account and Workload Identity provider whose condition
   says `assertion.environment=='staging'` (step 6 is the production one). The production
   service account must not be able to deploy to, or be used by, staging, and the
   production secrets must not be readable by the staging service. If staging is not behind Cloudflare
   (`ALLOW_NO_ORIGIN_SHIELD=True` instead of `CF_ORIGIN_TOKEN`), also raise the `REG_*`
   limits there — see "Registration abuse" below.
9. **Verify**: push a docs-only commit to `main` → CI → Deploy → green smoke test; then rehearse
   the rollback command on staging.

## Monitoring & alerts (GCP built-ins only)

- Uptime check on `/healthz` every minute → email alert to the team.
- **Error Reporting** (enable the API — zero code, parses Python tracebacks from Cloud Run
  logs automatically) + a log-based alert on `severity>=ERROR` → email. This catches
  unhandled 500s and permanently-failed outbox emails (core/outbox.py logs those at ERROR)
  the moment they happen, before any threshold trips. This only works because
  esports/settings/production.py configures LOGGING (review 2026-12-15): errors from
  `django.request` and everything else at WARNING go to stderr with their traceback, which
  Cloud Run ships to Cloud Logging. Without it Django's only handler for a 500 with
  `DEBUG=False` mails `ADMINS`, which is empty — keep it empty, the mail would carry form
  data. The log lines hold the exception and traceback, never request bodies, headers or
  cookies; check after the first deploy by forcing one error on staging and finding it in
  Error Reporting.
- Alerts: 5xx rate > 2% over 5 min; p95 latency > 2 s on `/vote/` or `/register/`;
  Cloud SQL connections > 80%; Cloud Run instance count at max for > 10 min.
- Daily during active phases: admin → Outbox emails filtered on `failed` (VIP invitations
  and manage-link emails that gave up after 5 attempts need manual follow-up).
- Dashboards open during launch hours: requests, 5xx, DB connections, held-vote share
  (`manage.py vote_report`), CF cache hit rate, CF analytics on `/static/*` (if the 3D files
  stop HITting, bandwidth becomes the top cost — fix the rule immediately).
- Client beacon: tier/fallback counts (frontend.md) — check daily with `python manage.py
  tier_report [--days 7]` (or admin → Tier stats); a rising FALLBACK rate on mobile = 3D
  regression. Counts only — no visitor data.

## Window runbooks

**Before each window (vote open, registration open, each event day):** set min-instances=1;
confirm SiteConfig datetimes (Riyadh); rehearse the user path on a real phone over mobile data;
confirm backup ran in the last 24 h. **After:** min-instances back to 0 (except during the
event span).

**Vote launch day:** the checklist in docs/voting.md. `/vote/` also waits for a complete
privacy notice (`check_privacy`): until then it shows the closed page and the home page has
no vote buttons, whatever the SiteConfig dates say.

**Vote review (runbook):** staff move held ballots in Admin → Ballots with the bulk actions
(each change is audit-logged). The phone and email on a ballot are typed, not verified, so
the one-vote rule works like this: only a **solved**, **not invalidated** ballot holds a
phone or email, and an unsolved ballot never does. Invalidating a ballot frees its identity.
"Count" or "Hold" on a **solved** ballot that comes back from invalidated **skips** it when
another live solved ballot already holds its phone or email (a yellow warning names how many
and their ids; nothing changes for them). "Count" also refuses any ballot whose phone or email
is already on a **counted** ballot. Holding an unsolved ballot never skips. A solved ballot
that arrives after staff counted an unsolved one with its phone or email is stored held with
reason `identity_counted`: decide which of the two stays (invalidate the other). The filter
`has_team` / `team_size` is for superusers; `vote_report` shows the held ballots by reason and
the team question over counted ballots. Two staff counting the same person's two ballots in
the same second cannot both succeed: the identity lock (docs/voting.md) makes the second one
see the first.

**Registration launch day:** seat race tests green on the deployed revision (run once against
staging); waitlist cap set; **`python manage.py check_privacy` prints "complete"** — while
the privacy notice has [placeholders] the app keeps registration closed, the home page
shows no Register links, and the SiteConfig admin refuses to set or change the
registration date (other fields can still be saved — core/privacy.py); a dry-run registration + withdraw +
promotion on staging; export CSV works; Turnstile widget visible on the form.

**Registration abuse (runbook):** the form has Turnstile plus app-side limits per client
network, per device (network + browser) and per phone number (registration/abuse.py,
`REG_*` settings; a refused request gets HTTP 429 and REG-RATE-LIMITED). "Network" is the
address for IPv4 and the /64 for IPv6 (one IPv6 line is a whole /64 — security assessment
2026-11-19, YV-07).

| Setting (env var) | Default | Counts |
|---|---|---|
| `REG_IP_ATTEMPTS_PER_10MIN` | 60 | **verified** submissions from one network in 10 minutes — only those that passed form validation AND Turnstile, so nobody can lock out the campus with junk or unsolved POSTs (YV-06) |
| `REG_IP_FLOOD_PER_10MIN` | 600 | all **non-refused** submissions from one network in 10 minutes — a ceiling that stops the *processing* of raw floods (each refused POST still writes one LIMITED row; those rows are excluded from the count, so the ceiling clears by itself) |
| `REG_IP_REGISTRATIONS_PER_DAY` | 36 | successful registrations from one network in 24 h |
| `REG_DEVICE_REGISTRATIONS_PER_DAY` | 12 | successful registrations from one address + browser in 24 h |
| `REG_PHONE_ATTEMPTS_PER_DAY` | 5 | submissions naming one phone number in 24 h (only those that passed Turnstile, so a script cannot lock out someone else's number) |

Key-scheme note: since the 2026-11-19 assessment these counts (and the vote burst limits)
are keyed by the HMAC of the client **network**, no longer of the exact address. Rows
written under an older key scheme never match the new keys — after such a deploy every
limit restarts from zero and the admin's hash-prefix search cannot connect a client's
pre- and post-deploy rows. Harmless while nothing is deployed; if the key scheme ever
changes again, do not deploy the change mid-vote or mid-registration window.

Why these numbers: most players register from the university network, and a campus
leaves the internet through **one shared address** — to the app, the whole campus is one
"client". A "device" is only that address plus the browser's user-agent text, which is
**identical for every phone of the same model and OS version**, so it cannot tell two
students apart. Tighter limits (the first version had 20 / 10 / 3) would have refused
real students on launch day. The defaults let half of all 72 places come from one network
in a day and a dozen from one phone model, and still stop a script from taking
everything; Turnstile and the Cloudflare rate rule are the finer controls. If real
players report REG-RATE-LIMITED on launch day, raise the matching `REG_*` variable on the
service (`gcloud run services update esports --update-env-vars REG_…=…`) — no deploy needed.

**Staging without Cloudflare** (`ALLOW_NO_ORIGIN_SHIELD=True`): the app then cannot see
visitors' real addresses and may see **every visitor as the same address**, so all testers
share one allowance. Raise the limits on that service before a rehearsal (e.g.
`REG_IP_ATTEMPTS_PER_10MIN=1000`, `REG_IP_FLOOD_PER_10MIN=5000`,
`REG_IP_REGISTRATIONS_PER_DAY=500`,
`REG_DEVICE_REGISTRATIONS_PER_DAY=500`), or the seat-race and dry-run rehearsals stop with
429 after a few registrations. Never copy those values to production.

Phone numbers are normalised strictly (security assessment 2026-11-19, YV-33): Arabic-Indic
and Persian digits become ASCII, spaces/dashes/brackets/direction marks are removed, and the
result must be `+9665` + 8 digits — anything else (letters, symbols) is refused, and a DB
check constraint enforces the stored form. Phone numbers are NOT
verified (no SMS provider — management decision DEC-16), so expect two failure modes:
- *A scripted wave of fake sign-ups*: admin → Registrations → the **network** column shows
  a hash prefix of the client IP each registration came from; search for it (or filter by
  date), select the fakes → action **Remove selected registrations** → give a reason. All
  selected rows are removed first, then free seats are filled from the waitlist in order
  (fakes on the waitlist are never promoted); every removal/promotion is in the AuditLog.
  Tighten `REG_*` or the Cloudflare rule if it continues.
- *Someone registered another person's number* (the owner gets "already registered"):
  verify the caller, then admin → Players → search the number → action **Release phone
  number** → reason. The squatter's registration is removed (waitlist promotes), their
  manage link stops working, and the owner can register normally and gets their own link.
Before the draw, staff review the confirmed list for obvious fakes.

**Event days:**
- Print before day 1: full bracket sheets per game, confirmed-player lists with phones
  (controlled copies, collected after), VIP guest list. **Paper is the master record**; the
  site mirrors it. Print from a desktop browser (Ctrl+P / ⌘P, A4 paper):
  - bracket sheets: `/staff/print/bracket/` (referee or admin; works in any phase, so
    print after the draw, before day 1; `?game=<slug>` reprints one game). Each sheet
    shows its print time — after a correction, reprint and replace the old sheet;
  - player lists with phones: `/staff/print/players/` (admin only; every view is
    audit-logged). Number the copies, hand them out, collect and shred them after the event;
  - VIP guest list for the door: `/staff/print/vips/` (admin only, audit-logged; names and
    organisations only, no contact details).
- Referees enter results on `/staff/results/` (fallback: Django admin; fallback: paper only,
  enter at night).
- Door staff: `/staff/checkin/` on their phones (fallback: searchable list; fallback: paper).
- **Staff sign-in on event days:** the venue Wi-Fi is one network to the app, and the login
  throttle counts failures per network (`STAFF_LOGIN_FAILURES_PER_NETWORK`, 20 in 15
  minutes): twenty failed sign-ins from the venue Wi-Fi lock **every** staff member on that
  network out for 15 minutes — referees and door staff in the middle of a match day.
  Staff sign in on **mobile data**, not the venue Wi-Fi, and stay signed in (sessions last
  12 hours). If a lockout happens anyway, an admin on mobile data runs
  `python manage.py unlock_staff_login` (see "Staff login throttle") to clear it at once.
- If the site is down: the event continues; restore from the latest revision/backup; never
  debug live during a final.

## Incident basics

- Staff account suspected compromised: deactivate user in admin (another admin), rotate their
  password+TOTP, check AuditLog for their actions, rotate `SECRET_KEY` if session theft is
  suspected (logs everyone out — acceptable).
- Data restore: Cloud SQL PITR to a new instance → point staging at it → verify → swap
  `DATABASE_URL`. Rehearse once before the event.

## Staff login throttle

`/staff/login/` (core/staff_login.py, security assessment 2026-11-19, YV-38) asks for
username, password **and** the 6-digit authenticator code on one page, and answers every
failure with the same message — it never confirms a right password before the code.
Failed attempts are stored as hashes only (`StaffLoginFailure`). While, in the last
`STAFF_LOGIN_WINDOW_MINUTES` (15), the typed username has `STAFF_LOGIN_FAILURES_PER_ACCOUNT`
(5) failures or the client network has `STAFF_LOGIN_FAILURES_PER_NETWORK` (20), the
password is not checked and the page says "Too many failed sign-in attempts". It clears by
itself when the window passes. To unlock someone at once (after verifying them):
`python manage.py unlock_staff_login`.
Someone hammering a staff username can keep that account locked: if it happens, switch on
the Cloudflare `/staff/` rule (Cloudflare checklist step 3) and unlock as above.

## Erasing one person (a request under notice S8)

The notice promises deletion on request. Admin delete is refused for everyone and, after
the draw, a player cannot be deleted at all (the bracket points at them), so the one way
is `erase_person` (core/management/commands/erase_person.py; the rules it shares with
`purge_pii` are in core/erasure.py).

**Who:** a superuser (admin), never door or referee staff. One person answers the request
mailbox listed in the notice; the same person runs the command.

**1. Verify identity first.** The request arrives from an unverified sender, and erasing
the wrong person's seat is irreversible. Any ONE of these is enough:
- the request comes from the email address stored on the registration or badge (admin →
  Players / Invitations; players gave an address only if they wanted the link emailed);
- the sender shows their own manage link (players) or badge link (visitors, exhibitors) —
  never ask them to paste it into a chat; a screenshot of the page is enough;
- reply to the STORED address (not the one that wrote) asking them to confirm, and wait.
Otherwise reply asking for proof (Arabic text: content-ar.md → ERASE-REPLY-VERIFY) and do
nothing. Someone who says they are under 18, or a parent writing for a child, goes to the
owner first (DEC-09 is open).

**2. Find the ids.** Admin → Players (search by phone) or Invitations. Write down the
Player id and/or Invitation id. A phone number typed as 05…, +9665… or Arabic digits all
work for `--phone`. A person who only voted has no Player or Invitation: use their phone
(`--phone`) or the email they typed on the vote form (`--email`, any letter case; the
domain may be typed in capitals or full-width, the command applies the same rule as the
form). `--email` finds ballots only; it does not look up players or invitations by email.
**Two limits to know before you run it:**
- `--phone`, `--player-id` and `--invitation-id` find ballots by the person's **phone** only.
  If the person also gave an email (on the vote form, or on the registration or badge), run
  `--email <address>` as well, or the ballot cast with that email and another phone stays.
- `--phone` blanks the **whole** ballot, including an email that may belong to someone else
  (a ballot is typed, not verified: it can carry the requester's phone and another person's
  email). That email's slot is then free too, so the other person could vote again. Look at
  the report's ballot count first; if it is not what you expect, stop and ask the owner.

**3. Report, then do it.** Run as a Cloud Run job (same image, same way as `purge_pii`):

```
python manage.py erase_person --phone 0551234567          # report only
python manage.py erase_person --phone 0551234567 --yes    # erase
python manage.py erase_person --player-id 12 --yes        # or by id
python manage.py erase_person --invitation-id 7 --yes
python manage.py erase_person --email name@example.com --yes   # the vote only
```

Give exactly one of `--phone`, `--email`, `--player-id`, `--invitation-id`.

The report prints ids and counts only (job output is kept in Cloud Logging, so it never
shows a name, phone or address). Read it before adding `--yes`: it says how many seats are
released, how many outbox rows go, how many ballots (and their ids) are erased, and whether
the person is in a drawn bracket.

What it does, in any phase: anonymises the Player (name, phone, email, manage link and
badge token — the old links and QR stop working); replaces their gamer tag with
`player-<id>` so a bracket keeps both sides of a played match; before the draw, releases
the seat and moves the waitlist up; scrubs and revokes every invitation with the same
phone (a checked-in one keeps its status, so attendance counts stay) and frees the phone
for anyone; deletes outbox rows and registration attempts for them; blanks typed reasons in
their audit rows and their admin history; writes one `person.erase` audit row (ids and
counts only, ballot ids included). **The vote:** every ballot with that phone (also the
phone of the player or invitation you selected by id) or, with `--email`, that email gets
its name, phone and email blanked. Status, chosen game, team answer and the hashes stay, so
the tally does not change. A person known only from a ballot is erased too. Afterwards the
phone and email are free again: the same person could vote a second time while the vote is
open. Brackets and print sheets are cached for 30 seconds, so the old tag can
show that long.

If the report says the person is **in a drawn bracket**, the slot stays: ask a referee to
record a forfeit in the next round in the normal way. If they are the only link between two
players, that is the referee's call, not the command's.

**4. Reply** (Arabic text: content-ar.md → ERASE-REPLY-DONE). Say what was removed and
that older database backups age out on their own schedule.

**Backups.** Automated backups and point-in-time recovery (GCP checklist) still hold the
person until they expire or the instance is deleted. Keep the erased ids (not names) in the
request mailbox thread. **After any restore from a backup, run `erase_person --player-id` /
`--invitation-id` again for every id erased before the backup's date**; the audit rows of
the restored database may not list them.

**Not covered by the command:** the organiser's sent-mail folder and exported CSVs (see
End of life), Cloud Run/Cloudflare request logs, and the vote's hashes (token, network,
browser: they cannot be tied to a person — docs/voting.md → Privacy).

## End of life (after the event)

1. Phase → archive: freeze results/winners/sponsors page; disable all forms.
2. Exports for organizer + Federation (audit-logged).
3. **Name an owner and a date before the event, and write them here:** purge owner
   `__________`, purge date `__________` (the retention deadline, DEC-08). The purge,
   the salt deletion and every item in step 4 belong to that one person; nothing in this
   list happens by itself.
   At the published retention deadline: run the PII purge command
   `python manage.py purge_pii --yes` (data-model.md → Retention; it refuses unless the
   site is archived — step 1); delete `SIGNALS_SALT`. The purge also anonymises the Django
   admin history (`django_admin_log`) of players, registrations, invitations and outbox
   mail — who did what and when is kept, the object's name (e.g. a VIP's) is replaced by
   "purged" (YV-37) — and deletes the staff-login failure hashes. It also blanks the
   free text staff typed into audit rows (removal and phone-release reasons; the row, its
   action and its object id stay) and gives every player a new badge token. Outbox rows are
   deleted outright, failed ones included. Ballot status, HMAC hashes and ASN stay;
   deleting `SIGNALS_SALT` is what makes the hashes unlinkable (data-model.md → Retention).
4. Outside the database (the purge cannot reach these — tick each one off):
   - **Cloud Run and Cloudflare request logs.** They record every URL: manage links
     (`/r/<token>/`), badge and invite links (`/invite/<token>/`), staff searches
     (`/staff/checkin/?q=<a name>`) and client IPs. Read the retention of the Cloud Logging
     buckets (Logs Storage → the `_Default` bucket; the console shows the days) and of
     anything Cloudflare keeps for the zone (Logpush destinations, security events), and
     check both against the published retention. Shorten the bucket's retention, then
     delete the buckets, sinks and Logpush jobs at teardown. Record the retention you
     found here: `__________` (not verified by the code or by this document).
   - **Exported CSVs** (admin `export.csv`, audit-logged — the log says when, not where
     they went) and the printed player/VIP lists (shredded after the event): list who
     downloaded them, ask them to delete the files from laptops, downloads and cloud
     drives.
   - **The final database dump** (next step): where it is, who holds the key, and the date
     it is destroyed. A dump taken before the purge still holds everything; take it after
     the purge unless the organiser needs the personal data and the notice allows it.
   - **The organiser's sent-mail folder and inbox.** Outbox mail leaves through the
     organiser's mail domain: check whether that mailbox keeps a copy of what it sends
     (many SMTP accounts do, in the Sent folder). If it does, that folder holds every
     manage-link and badge email with name and link, and bounces land in the inbox. Empty
     both, and the trash, and delete data-request threads once handled.
5. Final DB dump to the organizer's encrypted storage (per retention policy), then delete:
   Cloud Run services, Cloud SQL instance **and its backups**, Artifact Registry images,
   Scheduler jobs, secrets. Downgrade/close the billing account before trial end if nothing
   remains.
6. Optional: export the archive page as static HTML and host it free (e.g. the organizer's
   site) so the URL survives; then delete the GCP project entirely.
