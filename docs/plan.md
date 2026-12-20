# Plan — Timeline, Gates, Cut List, Open Decisions

Planned 2026-10-20 against the **earliest** plausible event (Nov 26–28). If the event lands in
early December, weeks 5–6 gain slack (spend it on polish and rehearsal, do not move gates
earlier than needed). Dates shift with DEC-01; the **sequence and gates are fixed**.

## Status log

- **2026-10-20** — W1 build largely done, ahead of schedule: Django skeleton, all five
  apps with models + migrations, phase gating, voting + anti-abuse, registration +
  waitlist, bracket + draw + results, invitations + check-in, outbox, staff admin,
  structure-only templates (theme pending DEC-15), **55/55 tests green** (incl. all
  concurrency tests on real PostgreSQL 16), ruff clean, CI workflow, Dockerfile.
  Local portable PostgreSQL 16 set up (`scripts/dev-db.ps1`). Remaining for W1/W2:
  DEC answers (esp. DEC-03 vote definition, DEC-15 design), 2FA enrollment flow check,
  GCP/Cloudflare setup per docs/operations.md.

- **2026-10-21** — Code pushed to GitHub org **YourVision-KSA** (repo
  `esports2-website` — it is **public**, see the 2026-10-21 checkpoint entry); owner invite sent to Yousef (pending
  acceptance); org profile branded from the official guideline PDF. Arena Night rev 3.1
  theme is implemented on the site (commit 761e9b5). Local smoke test green: `/`,
  `/vote/`, `/register/`, `/bracket/`, `/healthz`. Execution checklist
  added: `docs/tasks.md`.

- **2026-10-21 — CHECKPOINT `checkpoint-2026-10-21`** (git tag; restore with
  `git checkout checkpoint-2026-10-21`). Frozen state: W1 build complete on the Arena
  Night rev 3.1 theme, **59/59 tests green**, ruff clean. Infrastructure this day:
  GitHub org **YourVision-KSA** (public repo, `main` protected via ruleset: PR + CI
  required), work branch `dev-hussein`, owner invite to Yousef pending, branded org
  profile. New since W1 log: `enroll_totp` command (staff 2FA first-device enrollment,
  4 tests). A full logo-driven redesign (rev 4: event-logo palette, hero 3D controller
  scene, static logo panel) was built, then **reverted at the owner's direction** —
  it lives in history between `2f9746e` and `fc19a91` on `dev-hussein` and can be
  cherry-picked back selectively. Event logo source files are kept by the team outside the repo.
  Next up: DEC answers, GCP/Cloudflare (~Oct 29), design direction decision.

- **2026-10-21** — Owner supplied the event logo and asked for the site colours to follow
  it (no neon beams, no volt green). Implemented as frontend rev 4 "logo palette": colour
  tokens only (layout/motion unchanged), clean SVG redraw of the emblem as header lockup +
  favicon, placeholder photos regraded. The logo reads «تجمع الرياضات الإلكترونية» while
  SITE-NAME/hero still read «يوم …» → **DEC-02 needs a decision** (logo wording suggests «تجمع»).
- **2026-10-21 (Yousef)** — ⚠️ Overlaps the entry above: Hussein's rev 4 was reverted at
  the owner's direction, while Yousef received the logo the same day with a request to apply
  its colours; his rev 4 "logo palette" (PR #2) + hero 3D (PR #3) are therefore **held for
  owner confirmation** before merging to `main`.
- **2026-10-22** — **Owner approved the logo colours in principle** (rev 4 palette, PR #2 →
  unblocked). Photography and the game list/imagery **will change later** — keep images
  swappable (`static/img/`, `static/img/games/<slug>.jpg`) and game names data-driven.
- **2026-10-22 (security review)** — All of Yousef's branches merged to `main` (PRs #2–#10);
  full security review: no critical findings; 105/105 tests green on real PostgreSQL.
  Hardening applied: Cloudflare origin shield (`CF_ORIGIN_TOKEN`, core/middleware.py — M1),
  WIF restricted to `main` + required reviewers called out (M2), constant-time internal-token
  compare, 12 h staff sessions, CI actions pinned to SHAs, outbox failures log at ERROR
  without recipient PII, Error Reporting added to the monitoring checklist. Docs updated:
  operations.md (CF checklist 5–6, WIF, GitHub step 7, monitoring), voting.md (cookie 14 d),
  architecture.md (beacon clarification).
- **2026-10-22 — CHECKPOINT `checkpoint-2026-10-22-merged`** (git tag + branch
  `checkpoint/2026-10-22-merged`, same commit; restore with
  `git checkout checkpoint-2026-10-22-merged`). Frozen state: **all work is on `main`** —
  PRs #2–#9 (logo-palette rebrand, hero 3D, staff pages + privacy notice, live mirrored
  bracket, camera QR scanner, tier beacon, dormant Cloud Run deploy workflow), PR #10
  (stack consolidation) and PR #11 (security hardening M1/M2 + minor findings).
  **114/114 tests green** (local PostgreSQL 17 and CI PostgreSQL 16), ruff clean, CI green,
  no open PRs. Same-day full security review found no critical issues (details in the
  entry above). **Merge-process lesson:** the stacked PRs #3–#9 were based on each other,
  not on `main`, so merging "in order" landed each PR inside its parent branch and only
  #2/#6 reached `main`; PR #10 consolidated the rest. Next time: retarget each stacked PR
  to `main` after its parent merges, then merge. Dev-environment note: Hussein's Windows
  machine now has PostgreSQL 17 as a service (`postgresql-x64-17`, local db `esports`) —
  the full suite incl. concurrency marks runs locally. Owner-facing status update written
  (kept out of git). Next up: owner approvals
  (DEC-01..14, DRAFT strings, privacy placeholders), GCP + Cloudflare day ~Oct 29
  (now includes origin shield `CF_ORIGIN_TOKEN`, CSP header rule, Error Reporting +
  uptime alerts), staging rehearsal before the vote opens (~Nov 2).

- **2026-11-22** — Open PRs cleared, all work on `main`: PR #22 (Yousef's fixes for the
  2026-11-19 security assessment) reviewed at high effort — no blocking bugs; 7 minor
  findings fixed on the branch before merge, including the cause of its red CI: the
  `voting/turnstile.py` re-export shim made the tests' monkeypatch of
  `core.turnstile.verify` miss the view's call path, so tests hit the real Cloudflare
  siteverify (green locally only because the dummy `.env` secret is Cloudflare's
  always-pass test key). Shim removed; voting imports `core.turnstile` directly. Also
  new: `unlock_staff_login` command (runbook updated), /beacon/3d validates before
  counting against the network allowance, STAFF-LOGIN-* strings added to content-ar.md
  as DRAFT. PR #21 (trophy 3D scene + real graded game imagery) merged — last W5 code
  item done. Dependabot: gunicorn 27.0.1, three 0.187.0, meshoptimizer 1.3.0 merged;
  Django 6 closed (stack is 5.2 LTS, major ignored); vite 8 / node 26 / python 3.15
  majors held until after the event. Dev note: the full suite has 32 Windows-only
  failures on Hussein's machine (`/dev/null`, POSIX chmod asserts, WinError 10106 in
  settings subprocess tests — all test-portability issues from the audit-era test files,
  green on CI/macOS; fix pending, see docs/tasks.md). The original timeline (vote Nov 2,
  event Nov 26–28) has slipped — all gates remain blocked on DEC-01/03/04/05.

- **2026-12-07** — Project review and clean-up day. Code health: 355/355 tests (incl. 8
  concurrency on real PostgreSQL), ruff clean, bundle budgets OK. Gate-readiness QA audit:
  every code requirement of G1/G2/G3 is met; all three gates are blocked only by owner
  decisions (DEC-01/03/04/05 first) and the GCP/Cloudflare setup that needs them. Merged:
  PR #32 (QA fixes: Arabic form errors, staff login redirect, Arabic closed pages,
  placeholder rendering, Arabic email status), PR #33 (staff print kit — the never-cut
  printed fallback: bracket sheets not phase-gated, admin-only audited player/VIP lists),
  PR #34 (editorial fixes to DRAFT strings, still DRAFT), PR #35 (badge print button was
  dead under the production CSP), dependabot #29/#30. The original Nov 26–28 window has
  passed with DEC-01 open. Owner decision pack (Arabic, one line per decision with a
  recommendation, minimum timeline ≈ 3 weeks from the answers, ≈ 2 without the vote):
  https://claude.ai/artifact/5ncEvLnswGaHoFvnfi67Vb. DEC-17 note: making the repo private
  on the free org plan disables the `main` ruleset and the production approval gate.

- **2026-12-09** — Attendance badges built (owner request): visitors + booth exhibitors
  self-register at `/attend/` (Turnstile + privacy gate + phase gate registration..event)
  and get a game-styled QR entry badge (per-kind accent: player cyan, VIP gold, visitor
  magenta, booth ink) printed from `/invite/<token>/badge/`; confirmation email with the
  badge link via the outbox; repeat phone+kind re-sends the email only (DB partial unique
  constraint, no credential oracle). Door check-in and admin reuse the Invitation
  machinery via a new `kind` field. Phone-channel confirmation is WhatsApp self-share
  until an SMS provider is decided (**DEC-18**, new). New ATTEND-*/BADGE-*/EMAIL-ATTEND-*
  strings are DRAFT — owner review needed.

- **2026-12-14** — Attendance badges merged (PR #39) after a full check of `main` and the
  branch: tests, lint, bundle budgets, and a real run on a local server (visitor
  registration → QR badge → door lookup, confirm, repeat and invalid code). One gap fixed
  before the merge: nothing on the site linked to `/attend/` — the home hero now shows a
  button while attendance registration is open (`attend_open`, same phase + privacy gate
  as the view). Also: styled badge print button, consent tick box beside its sentence.
  **457/457 tests green.** Dependabot: Django 5.2.20 (#42), setup-node 7.2.0 (#40) and
  django-otp 1.8.1 (#43, 2FA tests green) merged; vite 8, node 26 and python 3.15
  stay held until after the event. Still not deployed — the gates remain blocked on
  DEC-01/04/05 and on the 7 privacy-notice placeholders (`manage.py check_privacy`), which
  keep both `/register/` and `/attend/` closed. The footer's social links are still `#`.

- **2026-12-15** — Read-only **supervisor** role (owner request: a colleague who can watch
  the event without being an admin). New Django group `supervisor` from `setup_roles`
  (eight `view_*` permissions: games, players, registrations, ballots, invitations,
  matches, audit log); same `/staff/` admin and TOTP as everyone, no new pages. Contact
  details, tokens and links are hidden from every non-superuser and all actions/exports
  are removed for them (`SupervisorSafeMixin`). Two existing holes closed while checking
  the admin classes: ballot bulk actions (count/hold/invalidate) ran for any user who could
  open the list, and any local field could be used as a changelist filter in the URL
  (`?phone__startswith=`), which confirms a phone, email or token. One rule changed on
  purpose: the Invitation admin used to be closed to everyone but superusers; view is now a
  plain permission, still without contact details, and add/change stay superuser-only.
  Steps to create the account: docs/operations.md. Tests 470 → 561.

- **2026-12-15** — Attendance hardening (**PR #46, reviewed and merged 2026-12-15**): the 2026-12-09
  team-audit work that had stayed uncommitted on Hussein's machine was reconciled onto
  `main` on top of the 2026-12-13 merge fixes without reverting any of them
  (post-Turnstile-only counting, neutral ATTEND-DUP wording, `ATTEND_PER_EMAIL` /
  `ATTEND_EMAILS_PER_ADDRESS` caps all kept). New on the branch: daily ceilings
  (`ATTEND_PHONE_ATTEMPTS_PER_DAY`, `ATTEND_CREATED_PER_NETWORK_DAY`,
  `ATTEND_EMAILS_PER_ADDRESS_DAY`), the resend throttle now keys on the badge's own
  `last_emailed_at` (migration 0005) so a different badge sharing the inbox cannot swallow
  a resend, claiming a staff-created CREATED row promotes it to SENT (its QR used to read
  INVALID at the door), ChoiceField errors in Arabic, and the kind radios in a
  fieldset/legend. 464/464 tests green on Windows, ruff clean, CI green.
  **Reviewed 2026-12-15** (security, QA over HTTP and code review, each independent) and
  fixed on the same PR: the form stores one spelling per mail domain, so full-width or
  soft-hyphen spellings no longer get a fresh email budget each; a staff-created row is
  promoted only when its badge email is really queued, with an `invitation.claim` audit
  row; migration 0005 backfills `last_emailed_at` from `sent_at`; the network daily
  default went from 500 to 3000 (the venue Wi-Fi is one NAT); an over-long booth name
  shows one error, not two; comments and docs now say the `/attend/` cache counters are
  per process. Known and accepted: the daily email cap is shared by every badge naming an
  address (docs/data-model.md → Email throttles).

## Timeline

| Week | Dates | Build focus | Milestone |
|---|---|---|---|
| W1 | Oct 20–26 | Django skeleton (apps, settings, CI, pytest+Postgres) · data model + migrations · phase gating · **voting module + its tests** · RTL base template (structure only; theme tokens + fonts land once DEC-15 delivers the design) | All DEC-01..11 answered; **DEC-15 design delivered**; voting logic green |
| W2 | Oct 27–Nov 2 | Anti-abuse complete (Turnstile, voter tokens, held bucket, burst report) · Django admin + 2FA + groups · **GCP + Cloudflare setup ~Oct 29** (operations.md checklists) · cache + abuse rehearsal on staging · vote-page content + counting rules | **GATE G1 — vote opens Mon Nov 2** |
| W3 | Nov 3–9 | Monitor vote (held share, bursts, daily `vote_report`) · **registration + waitlist + manage links + seat-race tests** · hero 3D scene integration starts | Vote closes Sun Nov 8 → publish counted+held totals |
| W4 | Nov 10–16 | Permits window (owner, off-site) · confirm games in DB · **bracket + results entry + audit** · **invitations + QR check-in** · email outbox · privacy notice + consent flow · content updated to confirmed games | **GATE G2 — registration opens Mon Nov 16** |
| W5 | Nov 17–23 | Monitor registration · send VIP invitations · trophy 3D scene · performance tiers + poster fallback + budgets · staff training · printed-fallback kit · **full event rehearsal** (fake result → bracket updates; QR scan; exports) | Rehearsal passed |
| W6 | Nov 24–28 | Close registration Nov 24 · random draw + seed brackets · dry run Nov 25 · **event Nov 26–28**: results + check-in live, stream links on | **GATE G3 — event day 1** |
| Wrap | Dec | Archive page · exports · PII purge at retention deadline · teardown (operations.md → End of life) | Project closed |

## Gates — what MUST be finished before each opens

**G1 (vote opens):** ballot flow + one-ballot constraint + held bucket + Turnstile verified
server-side · edge cache/rate rules verified with curl · counting rules published on /vote/ ·
staff admin with 2FA · monitoring + uptime alert on · voting tests green on the deployed
revision · final domain live. **NOT required for G1:** 3D scenes (static hero poster is
acceptable at vote time), registration, bracket, invitations.

**G2 (registration opens):** seat race / one-tournament / waitlist FIFO tests green · manage
link flow + withdraw · privacy notice + consent checkbox live · registration content for the
confirmed games · waitlist cap set · CSV export works · G2 rehearsal on staging done.

**G3 (event day 1):** draw done + brackets rendered · results entry works on a phone ·
check-in works on a phone (or its cut fallback) · printed bracket + player + VIP lists ·
staff trained, runbook printed · min-instances=1 for event days.

## Cut list (if behind — cut top-down, never cut below the line)

1. QR scanner page → door staff use the searchable guest-list page, or paper
2. Trophy 3D scene → static image (the hero scene is the identity; keep it)
3. Email outbox automation → manual emails + WhatsApp share links from admin (also stops the
   registration manage-link emails — the on-screen link remains the primary channel)
4. Waitlist self-service withdraw → admin does withdrawals manually
5. Live bracket polling (JSON endpoint) → server-rendered bracket, cache purge on each result
6. Custom `/staff/results/` page → referees use Django admin
7. Hero 3D interactivity reduced (no drag, parallax only) → still 3D, less input code

---
**Never cut:** seat-claim transaction correctness · one ballot per person and per browser · staff 2FA ·
server-side phase gating · backups/PITR · the printed event-day fallback.

## Decision log (owner input needed; owner = Your Vision)

| ID | Decision | Needed by | Status |
|---|---|---|---|
| DEC-01 | Final event dates + venue | ASAP (this week) | OPEN |
| DEC-02 | Public site name stays "يوم الرياضات الإلكترونية" or rebrands to "تجمع الرياضات الإلكترونية" | W1 | OPEN |
| DEC-03 | Vote definition: candidate game list, choices per ballot (provisional since 2026-12-16: pick 1, identified voter — name/phone/email, one vote per person; was pick 3 anonymous), window dates, counting-rules text approved | before G1 | OPEN |
| DEC-04 | Final domain + Cloudflare account owner | before G1 | OPEN |
| DEC-05 | GCP billing/trial account owner; sccc credit terms checked (contingency) | this week | OPEN |
| DEC-06 | University residency/hosting answer | before G1 (default: GCP Dammam) | OPEN |
| DEC-07 | Waitlist cap per game (suggest 8) + whether positions are shown to players (suggest yes) | before G2 | OPEN |
| DEC-08 | Registration fields final + privacy notice text + retention period (30–90 days) | before G2 | OPEN |
| DEC-09 | Under-18 policy (+ guardian consent text if allowed) | before G2 | OPEN |
| DEC-10 | Online play scope confirmed as "stream links only" | before G3 | ASSUMED YES |
| DEC-11 | Staff roster (admin/referee/door names) | W4 | OPEN |
| DEC-12 | VIP mail sender mailbox/domain; SPF/DKIM configured + test email passed | before W5 | OPEN |
| DEC-13 | Prize values / descriptions for the prizes section | before G3 | OPEN |
| DEC-14 | Confirm no payments (A5) and no national ID (A6) | this week | ASSUMED YES |
| DEC-16 | Phone-number verification for registration (SMS one-time code before a seat is confirmed). Needs an SMS provider + budget; SMS APIs are on the "deliberately not built" list (architecture.md). Until decided: Turnstile + app-side limits + staff removal/phone-release tools (operations.md → Registration abuse) — added after the 2026-11-13 audit | before G2 | OPEN |
| DEC-17 | Repository visibility: the GitHub repo is PUBLIC and its history contains internal content (see the owner's private note from the 2026-11-13 audit) — make it private, or accept that history | ASAP | OPEN |
| DEC-18 | SMS confirmation for attendance badges (/attend/): the owner asked for a message to the registrant's phone, but SMS APIs are on the "deliberately not built" list (architecture.md) and need a provider + budget (same blocker as DEC-16). Until decided: confirmation email + the badge link shown once on screen + a WhatsApp self-share button | before the event | OPEN |
| DEC-15 | **New design from /design** — the design artifact that becomes the design reference (theme tokens, fonts, 3D scene subjects, effects → recorded in docs/frontend.md). `reference/prototype.html` is content reference only | before the base template in W1 | **DELIVERED 2026-10-20** — "Tournament Broadcast" direction, 7 artboards: https://claude.ai/artifact/SNEBV9cXyS8YCmeJJfEvqG (tokens recorded in docs/frontend.md); owner sign-off pending |

When a DEC closes, record the answer here (edit the row, add the date) — this table is the
single place future sessions check before building anything that depends on an open decision.
