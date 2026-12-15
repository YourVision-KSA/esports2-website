# Tasks — unified checklist

Working checklist derived from `docs/plan.md` (the plan stays the source of truth for
sequence and gates — this file only tracks execution). Mark a task `[x]` when it is done.

## ✅ Done

### Foundation and setup

- [x] Django skeleton: project + 5 apps (core, voting, registration, bracket, invitations), settings, CI, Dockerfile
- [x] Data model + migrations, server-side phase gating
- [x] Voting module + anti-abuse (tokens, held bucket) + tests
- [x] Registration + 16-seat cap + waitlist FIFO + manage links + withdraw
- [x] Bracket + random draw + result entry + audit log
- [x] VIP invitations + QR check-in + email outbox
- [x] Staff admin (Django admin at `/staff/`) with groups
- [x] 55/55 tests green (incl. concurrency on real PostgreSQL 16), ruff clean
- [x] Local dev environment: portable PostgreSQL 16 (`scripts/dev-db.ps1`)
- [x] DEC-15 design delivered → "Arena Night" rev 3.1 theme implemented on the site
- [x] GitHub organization **YourVision-KSA** created, `esports2-website` pushed (the repo is public — DEC-17)
- [x] Org profile branded from `YOUR VISION Guide Line.pdf` (README, colors, logo assets)
- [x] Owner invitation sent to Yousef
- [x] Local smoke test 2026-10-21: `/`, `/vote/`, `/register/`, `/bracket/`, `/healthz` all OK
- [x] Yousef accepted the GitHub owner invitation (active org admin, 2026-10-21)
- [x] Yousef's Mac dev environment set up (README → Quickstart macOS); 59/59 tests green
- [x] **Rebrand to the event logo — frontend rev 4 "logo palette"** (Yousef, 2026-10-21,
      branch `dev-yousef`): colours from the owner's logo (cyan / magenta / silver on deep
      navy, soft glows, volt green removed), clean SVG emblem + header lockup + favicon,
      placeholder photos regraded. Details: `docs/frontend.md` → Theme tokens rev 4.
      Logo export files for the owner were delivered outside the repo.

### Code work since 2026-10-21 (all merged)

Checkpoint 2026-10-21: rebrand done and committed on `dev-yousef` (PR #2 → `main`).
Checkpoint 2026-10-22 (morning): hero 3D done on `feat/hero-3d` — superseded by the entry
below; the old restore point `checkpoint/2026-10-22` + tag `checkpoint-2026-10-22` remain.
**Checkpoint 2026-10-22-merged (current):** ALL of the work below is merged to `main`
(PRs #2–#11, incl. the security-hardening PR #11); 114/114 tests green; no open PRs.
Restore point: branch `checkpoint/2026-10-22-merged` + tag `checkpoint-2026-10-22-merged`.
Details + the stacked-PR merge lesson: `docs/plan.md` status log (2026-10-22 entries).
Order agreed — code work that did NOT wait on owner decisions:

- [x] Merge the rebrand PR after review (merged 2026-10-22 with the whole stack, PRs #2–#10)
- [x] **Staff pages for phones** (2026-10-22, branch `feat/staff-pages`): shared staff layout
      (who's signed in + logout, no public footer); results = Arabic round names, big
      winner cards (✓ + dim the other), score field, PRG + confirmation, game filter,
      Arabic errors; check-in = **look up → check ID → confirm** (nothing written on
      lookup), distinct ok/already/invalid cards, Arabic status chips, card list search.
      15 new tests. 20 new strings in content-ar.md are DRAFT (owner review).
- [x] **Privacy notice page** `/privacy/` (2026-10-22, branch `feat/staff-pages`): 10 sections,
      facts matched to the implementation (14-day voter cookie, HMAC-only IP/UA, gamer tags
      only in public, no national ID/payments); linked from the consent checkbox (new tab),
      the vote page and the footer; 4 tests. **All text DRAFT.**
- [x] **Live bracket** (2026-10-22, branch `feat/bracket-live`): `static/js/bracket-live.js`
      polls the 10 s edge-cached JSON every 15 s (paused on hidden tab, back-off 30→120 s on
      errors, 60 s after the final), patches cells in place with a short highlight, reveals
      the champion; matches now ordered round→slot (were unordered). Verified end-to-end:
      a result entered elsewhere appeared after ~14 s with no reload. 4 tests.
- [x] **Bracket redesign — mirrored tree** (2026-10-22, from Yousef's bracket mock-up): R16 →
      QF → SF → **final in the centre** ← SF ← QF ← R16; match numbers م1–م15; «فائز م{n}»
      in undecided slots; trophy + CHAMPION; pure-CSS connectors that **light up along the
      winners' paths** (live); per-game theme colour from the approved palette. Phones: same
      DOM restacked by round, two cards per row. Layout logic in `bracket/tree.py`. Round→day
      labels are DRAFT pending DEC-01. 7 tests.
- [x] **Camera QR scanner** on `/staff/checkin/` (2026-10-22, branch `feat/qr-scanner`):
      native BarcodeDetector where available, else jsQR in a Web Worker (iOS Safari; loaded
      only then). Scan → lookup (nothing written) → ID check → confirm; camera off while a
      guest awaits confirmation, auto-restarts for the next guest, ignores the code just
      handled for 6 s, released on hidden tab. Verified with a fake camera on both paths
      (native 2.9 s, worker 0.8 s). Scanner JS 1.3 KB + worker 46 KB gzip (budget 60 KB).
- [x] **Bug fixed: VIP invitation page returned 500 for every valid invitation** (QR PNG needed
      Pillow, not installed) → inline SVG QR; PR #6 straight to `main`, regression test.
- [x] CI job 3: `npm run build` + size budgets (`frontend` job, 2026-10-22)
- [x] **Deploy workflow** (2026-10-22, branch `ci/deploy-cloud-run`): `.github/workflows/deploy.yml`
      — after CI on `main`: build → Artifact Registry → migrate job → new revision → smoke test →
      rollback hint; keyless WIF, actions pinned to SHAs, `production` approval gate, staging via
      manual run. **Dormant until `GCP_PROJECT_ID` is set.** One-time setup commands:
      docs/operations.md → *Deploy setup*. Production `collectstatic` verified with the Vite
      bundles; Vite assets now cached 1 year by WhiteNoise.
- [x] **Hero 3D scene** — Yousef, 2026-10-22, branch `feat/hero-3d` (PR stacked on the
      rebrand PR). CC-BY "Dualsense" model cleaned (no PS logo/symbols), recoloured,
      21 MB → 362 KB; lazy loader, tiers, worker decode, chunked start-up (longest task
      ≈ 145 ms on a 4×-slowed phone), poster WebP 13 KB, budgets in CI. Licence credit
      moved from under the scene to a faint footer line (owner request 2026-10-22) —
      it must not be removed entirely (CC BY 4.0 condition).
- [x] **Tier beacon** (2026-10-22, branch `feat/tier-beacon`): `POST /beacon/3d` count-only
      (no PII, no cookie, ≤ 1 per tab session via sendBeacon) → `TierStat` daily counters,
      race-safe; `manage.py tier_report` shows the fallback share per device; admin
      read-only list. Ops: add `/beacon/*` to the Cloudflare BYPASS + rate-limit rules. 11 tests.

### Review, hardening and operations

- [x] Upload the org avatar (verified 2026-10-22: Your Vision logo is live on the org)
- [x] **Full review + merge of the feature branches** (2026-10-22): file-by-file security review
      of PRs #2–#9 (no critical findings), merged to `main` (stack consolidated via PR #10),
      verified 105/105 → 114/114 tests on real local PostgreSQL 17 (installed as a service).
- [x] **Security hardening PR #11** (2026-10-22): M1 origin shield (`CF_ORIGIN_TOKEN`,
      core/middleware.py — direct Cloud Run hits get 403, CF-Connecting-IP only trusted
      behind the shield), M2 WIF main-only + required reviewers, constant-time internal
      token compare, 12 h staff sessions, pinned CI actions, outbox ERROR logging without
      recipient PII, Error Reporting + CSP documented in operations.md. 9 new tests.
- [x] Owner status update (Arabic) written (kept out of git)
- [x] Verify staff 2FA enrollment flow end-to-end (left over from W1) — gap found and
      fixed 2026-10-21: new `enroll_totp` management command + 4 tests (59 total green)

## ⬜ Remaining — code (next session starts here)

- [x] Trophy 3D scene — merged 2026-11-22 (PR #21, with real graded game-card imagery)
- [x] **Security-assessment fixes merged** (2026-11-22): PR #22 reviewed (high review, no
      blocking bugs; 7 minor findings fixed on the branch, incl. a test bug that sent the
      tests' Turnstile token to the real Cloudflare endpoint — `voting/turnstile.py` shim
      removed) and merged. New: `unlock_staff_login` command, beacon validates before
      counting, STAFF-LOGIN-* strings as DRAFT in content-ar.md.
- [x] Dependabot triage (2026-11-22): merged gunicorn 27.0.1, three 0.187.0,
      meshoptimizer 1.3.0; **closed** Django 6 (stack fixed on 5.2 LTS, major ignored);
      **held until after the event**: vite 8 (#25), node 26-slim (#23), python 3.15-slim (#15).
- [x] Spot-check the hero + trophy 3D scenes after the three.js 0.187 bump — done
      2026-11-22 (headless Chrome screenshots: hero controller, trophy, game-card
      imagery all render; demo data, local server)
- [x] Windows test portability — fixed 2026-11-22: `os.devnull`-safe `setup_roles` call,
      POSIX-only file-mode assert, `SYSTEMROOT` passed to the settings subprocesses
      (WinError 10106). Full suite 279/279 green on Hussein's Windows machine.
- [x] **Entry badges + player QR check-in** (Hussein, 2026-11-24; spec
      `docs/superpowers/specs/2026-11-24-entry-badges-design.md`): print-ready badge
      pages for CONFIRMED players (`/r/<token>/badge/`, QR = new single-purpose
      `Player.checkin_token`) and VIP guests (`/invite/<token>/badge/`); door scanner
      at `/staff/checkin/` now checks BOTH kinds in (race-safe single-use, audited,
      admin reversal). New Arabic strings are DRAFT rows in content-ar.md
      (BADGE-TITLE/-PLAYER/-GUEST/-PRINT/-HINT) — need owner review.
- [x] **Print kit — the printed event-day fallback** (2026-12-07, G3 "printed bracket +
      player + VIP lists"): `/staff/print/bracket/` (referee + admin, not phase-gated,
      A4 landscape, one game per page, public data only), `/staff/print/players/` and
      `/staff/print/vips/` (admin only, audit-logged on every view, no-store; the VIP sheet
      has no contact details). New DRAFT strings PRINT-* in content-ar.md — need owner
      review. Runbook: docs/operations.md → Event days.
- [x] **QA gate-readiness audit + fixes** (2026-12-07, PR #32): G1/G2/G3 audited — every
      code requirement is met; the gates are blocked only by owner decisions and GCP/Cloudflare.
      Fixed: Arabic form errors (were Django's English), staff pages redirect an expired
      session to the login (was a dead-end 403), phase-gated POSTs show the Arabic closed page,
      `{% fill %}` tag puts placeholder values in the right place (e.g. the vote page showed the
      number after the final full stop), Arabic status words in the manage-link email,
      code-only strings documented in content-ar.md, `/vote/` routes corrected. 26 tests.
- [x] **Badge print button under the production CSP** (2026-12-07, PR #35): the inline
      `onclick` was blocked by the CSP (no `'unsafe-inline'`); now wired from `main.js`, and a
      template scan test forbids inline handlers/scripts.
- [x] **Editorial review of all 146 DRAFT strings** (2026-12-07, PR #34): 103 ready as-is,
      32 corrected (privacy-notice accuracy on cookies/Turnstile, door labels now cover player
      badges, number–noun grammar, terminology), 11 need owner facts. Still DRAFT — the owner
      approves. Owner decision pack (Arabic): https://claude.ai/artifact/5ncEvLnswGaHoFvnfi67Vb
- [x] **Browser dress-rehearsal fixes** (2026-12-07, 11 findings): badge name colour; Arabic CSRF
      failure page; honest 403 page with a way back; phase-aware home CTAs; vote count message
      keeps ticks; phone-specific error + tel input; byes labelled «تأهّل مباشر»; waitlist icon;
      Turnstile gated on the vote page; copy button for the manage link. 8 new DRAFT strings in
      `docs/content-ar.md` (ERR-CSRF, ERR-RELOAD, ERR-403, ERR-BACK-STAFF, ERR-PHONE-INVALID,
      MATCH-BYE, REG-COPY-LINK, REG-LINK-COPIED) await owner review.
- [x] Dependabot 2026-12-07: merged ruff 0.17.6 (#29) and sharp 0.35.6 (#30); vite 8 (#31),
      node 26 (#23), python 3.15 (#15) still held until after the event.
- [x] **Attendance badges** (2026-12-09 → merged 2026-12-14, PR #39): visitors and booth
      exhibitors self-register at `/attend/` and get a QR entry badge; door check-in reads
      it. The home hero links to the page while it is open. ATTEND-*/BADGE-*/EMAIL-ATTEND-*
      strings are DRAFT — need owner review. SMS confirmation: DEC-18.
- [x] Dependabot 2026-12-14: merged Django 5.2.20 (#42), setup-node 7.2.0 (#40) and
      django-otp 1.8.1 (#43).
- [x] **Attendance hardening — 2026-12-09 team-audit follow-ups** (2026-12-15, **PR #46,
      reviewed and merged**): daily ceilings (per-phone probing, per-network creation,
      per-address email), resend throttle keyed per badge (`Invitation.last_emailed_at`,
      migration 0005), claiming a staff-created CREATED row promotes it to SENT (its QR
      used to read INVALID at the door), Arabic `invalid_choice` error, kind radios in a
      fieldset/legend. None of the 2026-12-13 merge decisions reverted. Review fixes on the
      same PR: docs/plan.md → 2026-12-15. Before event day: set
      `ATTEND_CREATED_PER_NETWORK_DAY` from the expected attendance (default 3000).

- [x] **Supervisor role** (2026-12-15): read-only `supervisor` group in `setup_roles`; the
      Django admin hides contact details, tokens and network hashes from non-superusers and
      removes all actions (`core/admin.py` `SupervisorSafeMixin`). Fixed on the way: ballot
      bulk actions ran for any view-only user, and any local field (phone, email, token) could
      be used as a URL filter. No new Arabic strings (the admin is English). 91 new tests.

## ⬜ Remaining — code (small, known)

- [x] Gamer-tag label fallback is now Arabic (PRINT-GAMERTAG, registration/forms.py) when a
      game has no `player_id_label_ar` — fixed 2026-12-07 + test; the manage page's table
      header follows the same rule (was a hard-coded English `Gamer Tag`).
- [x] Draw with fewer than 8 players left empty round-of-16 matches that never produced a
      winner — fixed 2026-12-07: any 2..16 players now always reach a champion (empty
      matches are "void", lone-side matches are byes won by forfeit; no migration). 0 or 1
      players: the draw refuses. See docs/data-model.md → Draw; tests in
      `bracket/tests/test_underfilled_draw.py`.
- [ ] Before G2: decide whether to hide the home-page sponsor block while it only shows
      «[شعار]» placeholders (owner decision in the decision pack).

## ⬜ Remaining — needs an owner decision or content (Your Vision)

- [ ] Chase Your Vision for the open decisions in `docs/plan.md` — most urgent:
  - [ ] DEC-01 final event dates + venue
  - [ ] DEC-03 vote definition (game list, choices per ballot, window, counting-rules text)
  - [ ] DEC-04 final domain + who owns the Cloudflare account
  - [ ] DEC-05 GCP billing account owner
  - [ ] DEC-17 repository visibility — NOTE: on the free org plan, making the repo private
        silently disables the `main` ruleset and the `production` environment approval gate
        (part of the M2 hardening); private needs GitHub Team. See the decision pack.
  - [ ] DEC-02, DEC-06..09, DEC-11..14, DEC-16 (see the decision log table)
- [ ] Get owner sign-off on the design **with the new logo colours** (rev 4, branch `dev-yousef`)
- [ ] **DEC-02**: the logo says «تجمع الرياضات الإلكترونية» but SITE-NAME / hero title say
      «يوم الرياضات الإلكترونية» — ask which name the site uses (one-line change after)
- [ ] Owner review of the new DRAFT strings LOGO-TITLE / LOGO-SUB (`docs/content-ar.md`)
- [ ] Collect content: prize values (DEC-13), staff roster (DEC-11), VIP sender mailbox (DEC-12)
- [ ] Collect the event's social media links — the footer icons still point to `#`
- [ ] Fill the [placeholders] in the privacy notice (`/privacy/`) before registration opens
      (G2): data controller (Your Vision vs. university), contact email, hosting
      confirmation, retention days (DEC-08), under-18 policy (DEC-09), publish date.
      Ideally a quick legal read.
- [~] Vote-page counting-rules content — VOTE-RULES draft is already shown on `/vote/`;
      only owner approval of the text is left (DEC-03)

## ⬜ Remaining — infrastructure and operations

- [ ] GCP + Cloudflare setup per `docs/operations.md` (~Oct 29; needs DEC-04/05 first)
      — deploy workflow + step-by-step *Deploy setup* commands are ready (PR #9)
- [ ] → after DEC-05: run the *Deploy setup* checklist (≈30 min), then rehearse a rollback on staging
- [ ] Monitoring + uptime alert before G1 (vote opens ~Nov 2)
- [ ] Staging cache + abuse rehearsal (W2)

## ⬜ Later

- [ ] Company website project (new repo in the org; use the brand guidelines)
- [ ] W4–W6 event items per `docs/plan.md` timeline (rehearsal, draw, event days, wrap-up)
