# Routes — URL map, permissions, caching

Rule zero: **edge-cached pages contain no per-visitor state** (no CSRF token, no session
cookie set). Forms exist only on BYPASS routes. The home page links to forms; it never embeds
them.

Cache column = Cloudflare edge behavior (configured as cache rules, see docs/operations.md).
`s-maxage` set via `Cache-Control` response headers from Django.

## Public

| Route | Method | Phase gate | Cache | Notes |
|---|---|---|---|---|
| `/` | GET | all | 60 s | Single long page like the prototype: hero (3D), about, zones, schedule, prizes, rules, FAQ, sponsors, footer. Section anchors match the nav (`#tournaments` …). CTA buttons change per phase (vote / register / bracket); the vote and register buttons appear only while their route is really open (`vote_open`, `registration_open`, `attend_open` in core/context.py — phase AND a complete privacy notice). No forms. |
| `/vote/` | GET | vote (shown in every phase) **and, inside the window, a complete privacy notice** (core/privacy.py) | **BYPASS** | In the vote window: ballot form (the candidate games as radio buttons, name, phone, email, consent checkbox, the team question) + Turnstile widget + published counting rules — but while the privacy notice still has [placeholders] the window shows the closed page (PHASE-SOON) instead, with no form and no voter cookie (the vote stores hashed network/browser data, so it waits for the notice like `/register/` and `/attend/`). Before it opens: the closed page (PHASE-SOON). After it closes: the same totals page as `/vote/results/`. |
| `/vote/` | POST | vote **and a complete privacy notice** | BYPASS | Refused with 403 (the closed page) while the notice is incomplete; otherwise casts the ballot and answers on the same URL — there is no separate done page. Fields: `choices` (exactly one candidate game), `full_name`, `phone`, `email`, `consent`, `has_team` (`yes` or `no`), `team_size` (2–5, required after `yes`). Sets/reads the signed voter-token cookie. Check order (voting/views.py, docs/voting.md flow step 2): phase and privacy notice, then ticks (400, VOTE-COUNT text), then cookie (400, re-issued, ask to resend), then voter details (400, errors under the fields), then Turnstile, then `cast_ballot`. A typo in the ticks or the details never spends the Turnstile token. Answers: VOTE-DONE for a stored ballot (counted or held); VOTE-DUP when the browser token already has a ballot, or a second SOLVED ballot arrives for a phone or email that a live solved ballot holds (one vote per person: phone and email are unique among live, solved ballots, the token among all ballots); an unsolved ballot with a taken phone or email is stored held and gets VOTE-DONE. VOTE-DUP therefore tells a visitor who solved the challenge that a phone or email has voted; whether it stays is an open owner decision (review 2026-12-16, A7). A network that already has `VOTE_UNSOLVED_PER_NETWORK_HOUR` unsolved ballots in the hour gets VOTE-DONE but nothing is stored. Rate-limited at edge + app. |
| `/vote/results/` | GET | after vote closes | BYPASS | Totals page (counted votes per game + counted/held totals, docs/voting.md). Before or during the vote: the closed page — the live tally stays hidden. |
| `/register/` | GET | registration | BYPASS | Game chooser with live seats-left (server-rendered; indicative). |
| `/register/<game-slug>/` | GET/POST | registration **and a complete privacy notice** (core/privacy.py) | BYPASS | Turnstile widget; POST verified server-side (fail or outage → rejected, retry) and rate-limited at edge + app (registration/abuse.py → 429). The registration form; on success redirect to the manage page and show the manage link prominently (REG-SAVE-LINK). If an email was provided, the manage link is also queued to it via the outbox (REG-LINK-EMAILED); email remains optional. |
| `/r/<manage_token>/` | GET | registration..event | BYPASS | Player status page: game, confirmed/waitlist position, schedule of their matches. Links to the badge when CONFIRMED. |
| `/r/<manage_token>/badge/` | GET | registration..event | BYPASS | Print-ready entry badge (CONFIRMED players only; otherwise uniform 404). QR = the single-purpose `checkin_token`, **never** the manage token. |
| `/r/<manage_token>/withdraw/` | POST | registration | BYPASS | Withdraw (confirm step). Triggers waitlist promotion. |
| `/bracket/` | GET | event..archive | 30 s | Overview of all confirmed games' brackets (server-rendered). |
| `/bracket/<game-slug>/` | GET | event..archive | 30 s | Full tree for one game. Progressive page: works without JS; with JS (`static/js/bracket-live.js`) polls the JSON endpoint every 15 s while visible (back-off on errors, 60 s after the final) and patches cells by `data-match="<round>-<slot>"`. |
| `/api/bracket/<game-slug>.json` | GET | event..archive | **10 s** | Flat match list for polling. The ONLY JSON endpoint. No PII beyond player display names/gamer tags. |
| `/attend/` | GET/POST | registration..event **and a complete privacy notice** (core/privacy.py) | BYPASS | Attendance registration (attendance-badges spec 2026-12-09): visitors and booth exhibitors self-register for a QR entry badge. Turnstile widget; POST verified server-side (fail or outage → rejected, retry). Creates a SENT `Invitation` of kind visitor/booth and queues the confirmation email with the badge link (EMAIL-ATTEND-*). On success the badge link is shown ONCE plus a WhatsApp self-share button (DEC-18). A repeat phone+kind only re-sends the email to the stored address — the link is never re-shown (no credential oracle). Reached from the home page: a hero button shown only while this route is open (`attend_open` in core/context.py — same phase + privacy gate). |
| `/invite/<token>/` | GET | all | BYPASS | Guest view: name, date, venue, QR code rendered client-side or as inline SVG. 404 for unknown/revoked tokens (uniform response, no token-validity oracle beyond this). |
| `/invite/<token>/badge/` | GET | all | BYPASS | Print-ready badge for every `Invitation` kind — VIP guest, visitor, booth exhibitor (same validity rules + uniform 404 as the invite page; QR data = the invite URL, unchanged). Per-kind label + accent colour. |
| `/healthz` | GET | all | BYPASS | 200 + DB ping. Used by uptime checks. |
| `/beacon/3d` | POST | all | **BYPASS** | Count-only hero-3D outcome beacon (`navigator.sendBeacon` from the home page, ≤ 1 per tab session): `o` ∈ high/mid/low/fallback/reduced, `d` ∈ mobile/desktop → +1 on `TierStat`. CSRF-exempt (sent from an edge-cached page without a token); body ≤ 200 B; 204 / 400 / 429; rate-limited at the edge and per client network in the app (`BEACON_PER_NETWORK_10MIN`). No PII, no cookie. |
| `/privacy/` | GET | all | 60 s | Privacy notice (DEC-08, PDPL). Static content from core/content.py (PRIVACY_*). Linked from the registration consent checkbox (new tab), the vote page and the footer. No forms. Must be final before G2. |
| `/credits/` | GET | all | 1 h | Licence notices for third-party assets (CC BY 4.0 hero model). Linked from the hero's "3D INTERACTIVE SCENE" badge. English legal text. No forms. |

Phase-gated POST outside its window → 403 with the Arabic closed message (the same themed page as the GET, status 403, no-store). GET → closed-state
page. Both enforced in the view via `current_phase()`, regardless of what links exist.

## Static assets

| Path | Cache |
|---|---|
| `/static/**` (hashed filenames via ManifestStaticFilesStorage + Vite manifest) | 1 year, immutable |
| includes `*.js, *.css, *.woff2, *.glb, *.ktx2, *.webp, *.svg` | explicit CF cache rule — glb/ktx2 are NOT cached by default |

## Staff (all BYPASS, HTTPS, login + TOTP 2FA required)

| Route | Role | Notes |
|---|---|---|
| `/staff/` | per-model perms (admin, supervisor read-only) | Django admin: Games, SiteConfig (admin only), Ballots (count/hold/invalidate actions; a ballot whose change would clash with another live ballot's phone or email is skipped with a warning, and counting refuses a phone or email that already has a counted ballot), Players/Registrations (remove, promote shown), Invitations (create, mark sent, revoke, CSV export), OutboxEmail, AuditLog (read-only). CSV exports admin-only + audit-logged. **Supervisor** (read-only, 2026-12-15): list and detail pages for Games, Players, Registrations, Ballots (filter by chosen game for the vote count), Invitations (all kinds), Matches and the AuditLog (who/what/when, no before/after) — no add, change, delete, action or export, no SiteConfig, Outbox or users. Contact details (including a ballot's voter name, phone and email), tokens, invite/badge links and network hashes are not shown, and cannot be searched or filtered by (400 on a hidden field in the URL). |
| `/staff/results/` | referee, admin | Mobile-friendly result entry: playable `pending` matches (optional `?game=<slug>` filter) → tap winner → optional score → save (POST/redirect/GET with a confirmation message). Thin wrapper over the result-entry transaction; a second phone entering the same match gets an Arabic error, first entry kept. (Cut-list item: fall back to Django admin.) |
| `/staff/checkin/` | door (`invitations.checkin_invitation` only), admin | Camera QR scanner (`frontend/src/scanner.js`: getUserMedia + native BarcodeDetector, jsQR worker fallback) → **lookup** shows guest name/org (nothing written) → staff check ID → **confirm** → atomic check-in. Manual token/URL entry + searchable guest list feed the same lookup. Resolves BOTH QR kinds: VIP invitation tokens and player badge tokens (`Player.checkin_token`, valid only with a CONFIRMED registration — entry badges 2026-11-24). (Cut-list item: list page only.) |
| `/staff/print/bracket/` | referee, supervisor (both `bracket.view_match`), admin | Printed fallback (print kit 2026-12-07): bracket sheets, one A4-landscape page per confirmed game (optional `?game=<slug>`). **Not phase-gated** — printed before day 1 while `/bracket/` still says "soon". Same match numbers (م1–م15) and gamer tags as the public tree; results already entered are printed, open slots are blank lines. Public data only → no audit row. Door → 403. The supervisor may open it: it is the public tree (gamer tags only). |
| `/staff/print/players/` | **admin only** (superuser) | Printed fallback: CONFIRMED players per game (one A4 page each) with full name, gamer tag, **phone** and a tick box. PII: superuser-only even if a group holds `view_player`, `no-store`, **every view writes an AuditLog row** (`print.players`, count) — same rules as the CSV exports. Controlled copies, collected after the event. |
| `/staff/print/vips/` | **admin only** (superuser) | Printed fallback for the door: SENT and CHECKED_IN invitations with guest name, organisation and a tick box — **no contact details** (the sheet goes to door volunteers). Superuser-only, `no-store`, audit-logged on every view (`print.vips`). |

Admin path note: serve Django admin at `/staff/` (not `/admin/`) and rate-limit login at the
edge. Door/referee users get is_staff with narrow permissions via groups
(`manage.py setup_roles`): **door** holds only `invitations.checkin_invitation` — no admin
model at all, so no VIP contact details; **referee** holds view/change Match (results page
+ read-only Match admin; corrections are admin-only); **supervisor** holds only `view_*`
permissions (game, player, registration, ballot, ballotchoice, invitation, match,
auditlog). Every action and every export is superuser-only (a non-superuser gets no action
menu at all; Django would otherwise let a view-only user run a custom action), add/change
on Invitation stays superuser-only, and for a non-superuser the Player, Registration,
Invitation, Ballot and AuditLog admins list only the fields named in
`supervisor_fields` (core/admin.py `SupervisorSafeMixin`). Invitation status, registration
status and ballot status are read-only on change forms and move only through audited
actions/services (audit 2026-11-13). `/staff/results/`, `/staff/checkin/` and `/staff/print/*` check
staff + permission + a verified TOTP device (core/staff.py) themselves; the two print
lists with personal data also require a superuser (the supervisor included) (`staff_page(..., superuser_only=True)`).
Print pages have no print button (an inline `onclick` is blocked by the production CSP);
staff use the browser's Print, and the shared `@page { margin: 0 }` keeps the browser's
header/footer (page URL) off the paper.

## Tokens in URLs

`<token>` in `/r/…` and `/invite/…` is matched by `core.converters.TokenConverter`
(`[A-Za-z0-9_-]{1,64}`, the output of `secrets.token_urlsafe`). A segment of any other
shape (a NUL byte, spaces, 5,000 characters) does not match a route and gets the **same
themed 404** as an unknown token — no oracle, and nothing odd ever reaches the database.
Tokens typed or scanned at `/staff/checkin/` go through `core.security.is_token` the same
way: a malformed one is answered with CHECKIN-INVALID, like an unknown one. A
non-numeric `match_id` posted to `/staff/results/` re-shows the page with STAFF-ERR-SAVE.

## Error pages

Custom 403/404/500 in the site theme, Arabic, static-cacheable, no dynamic data. Cloudflare
"always online" may serve stale content pages if origin is down — acceptable by design.
