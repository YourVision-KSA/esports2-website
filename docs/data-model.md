# Data Model

Architectural level: entities, fields, constraints, state machines, and the transactional
rules. Field types are indicative; exact Django field choices are the implementer's call —
**the constraints are not negotiable**. App ownership in parentheses.

Conventions: every table gets `created_at`/`updated_at`; PKs are default Django bigint ids;
"active" means status in the set noted per model. All datetimes stored UTC (`USE_TZ=True`).

## Game (core)

The three (candidate, then confirmed) tournaments. Game names are DATA, not hardcoded —
the vote decides which are confirmed.

| Field | Notes |
|---|---|
| slug | unique, e.g. `rocket-league` |
| name_ar / name_en | display names (Arabic shown; English for IDs/HUD labels) |
| platform | e.g. PS5 / PC (display only) |
| status | `candidate` → `confirmed` \| `cancelled` |
| seats | default 16 |
| waitlist_cap | default 8 (DEC-07) |
| display_order | int |
| player_id_label_ar | label for the per-game player ID field (e.g. "معرّف EA") |

Registration and brackets exist only for `confirmed` games.

## Ballot + BallotChoice (voting)

One ballot per voter token **and per person** (2026-12-16 vote redefinition, Hussein:
the voter enters name, phone and email; one vote each, one game only). Choices per
ballot = `CHOICES_PER_BALLOT` setting (DEC-03): a constant 1 since 2026-12-16 (was 3),
not an environment setting; the system check `voting.E001` refuses to start otherwise,
because the page only renders radio buttons.

**Ballot**

| Field | Notes |
|---|---|
| token_hash | **unique** over all ballots, whatever their status — HMAC-SHA256 of the voter token; the one-ballot-per-browser rule |
| voter_name | voter's name as typed (PII — wiped by purge_pii and by erase_person for the matching person) |
| voter_phone | normalized `+9665XXXXXXXX` (registration's normalize_phone); PII. **Unique only among live, solved ballots**: `uniq_ballot_voter_phone`, condition non-blank AND `turnstile_passed` AND `status` ≠ `invalidated` (migration 0005) — one vote per phone. An unsolved or invalidated ballot does not take the slot |
| voter_email | local part as typed, domain IDNA/lower (attend form's rule); PII. **Unique on `Lower()` only among live, solved ballots**: `uniq_ballot_voter_email`, same condition as the phone (migration 0005) — one vote per email |
| has_team | nullable bool — team question asked on every ballot (2026-12-16); NULL = the ballot pre-dates the question. Not PII: survives purge_pii |
| team_size | nullable 2–5 — only when has_team is true |
| status | `counted` \| `held` \| `invalidated` |
| turnstile_passed | bool |
| ip_hash, ua_hash | HMAC-SHA256 with `SIGNALS_SALT`; raw values never stored. ip_hash is of the client network (IPv4 address / IPv6 /64) |
| asn | bigint (32-bit ASNs), nullable; from the Cloudflare `X-Client-ASN` header, only via the origin shield |
| signals | JSON: coarse heuristics (header anomalies, timing). No raw PII |
| held_reason | short code: why the ballot was (last) held; set by classification or `staff_review` when staff hold it; kept as history after it is counted |
| invalidated_reason | short code; set only while the ballot is invalidated (cleared when staff move it back) |
| invalidated_by | FK → staff user, nullable; set only while invalidated; every move is audit-logged |

**BallotChoice**: ballot FK, game FK, `unique(ballot, game)`. App validates count ==
CHOICES_PER_BALLOT and games are `candidate`.

State machine: `counted ↔ held ↔ invalidated`. Every move is a staff action in the admin and
audit-logged; a ballot is never deleted. Moving a ballot back out of `invalidated` (or into
`counted`) is subject to the one-vote rule: the action skips it, with a warning, if another
ballot already holds its phone or email (voting/admin.py, docs/voting.md → one vote per
person).
Tallies are computed queries over `status=counted` — never stored counters.

## Player + Registration (registration)

**Player**

| Field | Notes |
|---|---|
| full_name | required |
| phone | required, normalized `+9665XXXXXXXX` (Arabic-Indic/Persian digits → ASCII, strict check); **unique** (one player identity per phone); DB check constraint allows only that form or the `purged-<id>` / `released-<id>` placeholders |
| email | optional; if given, the manage link is also emailed via OutboxEmail at registration |
| manage_token | **unique**, ≥128-bit urlsafe random; the secret manage link. Store a hash if feasible; minimum bar: unguessable + never logged |
| consent_at | datetime; privacy-notice consent checkbox timestamp |
| checkin_token | **unique**, ≥128-bit urlsafe random, stored in plain (like Invitation.token): single-purpose badge-QR token — the door scan can only mark attendance, never reach the manage pages. Never shown on the manage pages |
| checked_in_at / checked_in_by | door check-in record (entry badges 2026-11-24): single-use via conditional UPDATE (`registration/services.py check_in`), only while a CONFIRMED registration exists; reversal is the audited admin action `undo_checkin_action` |
| (age/guardian fields) | pending DEC-09 — leave out until decided |

**Registration**

| Field | Notes |
|---|---|
| player FK, game FK | |
| status | `confirmed` \| `waitlisted` \| `withdrawn` \| `removed` |
| waitlist_position | int, nullable; dense FIFO order among waitlisted of that game |
| game_player_id | the per-game ID (EA ID / Activision ID / Epic ID) — lives here, not on Player |
| promoted_at / withdrawn_at | datetimes, nullable |

Constraints:
- **One tournament per player**: partial unique index on `player` WHERE
  `status IN ('confirmed','waitlisted')`.
- `unique(player, game)` overall (no re-register after withdrawal without staff help; keeps
  history clean).

**Seat-claim transaction (the seat race)** — the critical path:
```
BEGIN;
  SELECT ... FROM game WHERE id=? FOR UPDATE;           -- serialize per game
  n_confirmed = COUNT(registrations WHERE game=?, status='confirmed')
  IF n_confirmed < game.seats:        status='confirmed'
  ELIF n_waitlisted < waitlist_cap:   status='waitlisted', position=n_waitlisted+1
  ELSE:                               reject ("اكتملت المقاعد")
  INSERT registration;                 -- partial unique index backstops the one-tournament rule
  IF player.email IS NOT NULL:
    INSERT outboxemail (manage-link message, EMAIL-MANAGE-* in content-ar.md)  -- same transaction
COMMIT;
```
**Waitlist promotion** (on withdraw/remove of a confirmed seat): same `FOR UPDATE` on the game
row → promote lowest `waitlist_position` to `confirmed`, decrement positions above it, audit-log.
Promotion is manual-notification only (no player emails in scope): admin sees promotions in
the admin list and contacts the player.

State machine: `confirmed → withdrawn|removed`; `waitlisted → confirmed (promotion) |
withdrawn | removed`. Registrations freeze when the phase leaves `registration`.

**RegistrationAttempt** (audit 2026-11-13): one row per POST to the registration form —
`ip_hash`, `ua_hash`, `phone_hash` (HMAC with `SIGNALS_SALT`, never raw values), game,
outcome (registered / invalid / limited / turnstile / duplicate / full), registration FK
(nullable), created_at. Feeds the app-side rate limits and the staff "network" column;
deleted by `purge_pii`. `ip_hash` is of the client network (IPv4 address / IPv6 /64).

**StaffLoginFailure** (security assessment 2026-11-19): one row per failed `/staff/login/` —
`username_hash` (HMAC of the typed, lower-cased username), `network_hash`, created_at.
Feeds the login throttle (core/staff_login.py); rows older than a day are deleted on each
failure; all deleted by `purge_pii`.

Staff removal (one or many, `services.remove_registrations`): under the game lock, mark ALL
selected rows `removed` first, then fill free seats FIFO from the remaining waitlist and
renumber it; each removal (with reason) and promotion audit-logged. Phone release
(`services.release_phone`) additionally detaches the phone and invalidates the manage link.

## Match (bracket)

Fixed single-elimination tree of 15 matches per game, created at draw time.

| Field | Notes |
|---|---|
| game FK | |
| round | 1=round-of-16 … 4=final |
| slot | position within round (1..8, 1..4, 1..2, 1) |
| player1 FK / player2 FK | nullable until fed |
| winner FK | nullable; must equal player1 or player2 (DB CHECK) |
| score_text | free text, e.g. "3–1" (referee-entered; no per-game score schema) |
| status | `pending` → `done` \| `forfeit` |
| next_match FK + next_slot (1|2) | where the winner advances; null for the final |

Constraints: `unique(game, round, slot)`.

**Result-entry transaction**: lock the match row → set winner/score/status → write winner into
`next_match.playerN` → AuditLog(before/after). Correcting a result (admin only): reverse
downstream propagation only if downstream matches are still `pending`; otherwise refuse and
require manual admin intervention (log the attempt).

**Draw**: when registration closes, a management command seeds matches from confirmed
registrations by **random draw** (seedable RNG, logged). 2..16 confirmed players are
accepted; with 0 or 1 the draw refuses (`ValueError`, nothing is created, no audit row).

**Under-filled brackets (fewer than 16 players)**: the tree is always the full 15 matches.
Round-1 seats are filled in the spread order 1,5,3,7,2,6,4,8 (first 8 players = player1
seats, the rest = player2 seats), so lone players land in different quarters/halves.
- A round-1 match with exactly one player is a **bye**: `forfeit`, the lone player wins and
  advances at draw time.
- A match that can never have a player is **void**: every round-1 match with no players,
  and any later match whose two feeders are both void. Void matches stay `pending` with no
  players and are never listed for result entry. The set is *derived*
  (`services.void_match_ids`), not stored, so there is no migration and it cannot drift.
- A later match with exactly one non-void feeder is also a bye: when that feeder's winner
  arrives (at draw time or through `enter_result` / a correction), `services._propagate`
  marks the match `forfeit` with that player as winner and moves them on, recursively.
  The audit row of the result that triggered it lists these in `after.auto_forfeits`.
- A referee never resolves a bye or an empty side: `enter_result` refuses a match that
  does not have both players (the page shows STAFF-ERR-SAVE), and `_propagate` refuses to
  write a winner into a match that is already decided — only a pending match, or a bye
  (which is rewritten when a correction changes who advances), accepts one (review
  2026-12-15).
- `correct_result` treats byes as "not played": it looks past them to the first real
  downstream match and refuses only if that one is no longer `pending`.
- Public page and print sheets show void matches dimmed (`void` / `print-void`, empty
  status) and a side fed by a void match reads "—" instead of «فائز مN». The JSON API
  still lists all 15 matches. The meta line counts only non-void matches.
- Result: every count from 2 to 16 ends with a champion after exactly (players − 1)
  real results.

## Invitation (invitations)

| Field | Notes |
|---|---|
| kind | `vip` (default; staff-created in the admin) \| `visitor` \| `booth` (both self-service via `/attend/` — attendance badges 2026-12-09). All kinds share token, badge page and door check-in |
| guest_name, organization | shown to door staff for ID check; organization required for `booth` (the booth's name on the badge) |
| contact_email / contact_phone | at least one; for self-service kinds both are required (email carries the badge link; phone normalized `+9665XXXXXXXX` like Player.phone) |
| token | **unique**, ≥128-bit urlsafe random; QR encodes `https://<domain>/invite/<token>` |
| status | `created` → `sent` → `checked_in` \| `revoked`. Self-service rows are born `sent` (their confirmation email is queued in the same transaction, and only SENT badges check in) |
| sent_at / checked_in_at | datetimes |
| last_emailed_at | when the badge email was last queued for THIS row (per-badge resend window, team audit 2026-12-09) |
| consent_at | nullable: when a self-service attendee ticked the privacy-notice box (set by `register_attendee` on creation only, like `Player.consent_at`; NULL for staff-created VIP rows, whose people never saw the form; a repeat registration does not move it). `editable=False`, shown nowhere public and not in the admin form. Rows created before migration 0006 stay NULL (no backfill: the time was never recorded) |
| checked_in_by | FK → staff user |

**uniq_active_attendee_phone**: partial unique constraint on (kind, contact_phone) for
kind ∈ {visitor, booth}, status ≠ revoked **and contact_phone ≠ ''** — two concurrent
`/attend/` posts with the same phone cannot both create a row. Empty phones are exempt
(review 2026-12-09): staff may record walk-in visitors without one, and purge_pii blanks
every contact_phone in a single UPDATE. The repeat submitter never sees the existing
badge link; the stored email gets it again (no credential oracle via phone numbers).

**Email throttles** (reviews 2026-12-09/2026-12-13; team audit 2026-12-09, services.py):
the resend window is per BADGE (`last_emailed_at`, checked and queued under
`select_for_update` so N simultaneous repeats queue one email, not N) — an email about a
different badge sharing the inbox doesn't swallow this badge's resend. On top of that,
one ADDRESS receives at most `ATTEND_EMAILS_PER_ADDRESS` badge emails per 15 minutes and
`ATTEND_EMAILS_PER_ADDRESS_DAY` per day, counted in OutboxEmail rows under the
per-address advisory lock — the creation path checks this too, so rotating fresh phone
numbers past the constraint cannot bomb a typed inbox (the row is still created and the
badge link still shown on screen; only the email is skipped). The form stores one
spelling per mail domain (IDNA, lower case — `AttendanceForm.clean_email`), so
full-width or soft-hyphen spellings of a domain share the same budget (security review
2026-12-15). Known trade-off of the daily cap: it is shared by every badge naming the
address, so someone who types a stranger's address on six registrations uses up that
address's emails for the day and its owner's own resend is then skipped; the owner is
still admitted at the door, where staff find the badge by name search
(`/staff/checkin/`).

A repeat against a staff row still in `created` promotes it to `sent` (with sent_at)
when, and only when, the badge email is queued — otherwise the emailed QR would read
INVALID at the door. A row with no stored address, or one whose email was throttled,
stays `created`: nobody received a badge, so typing its phone must not activate it. The
promotion writes an `invitation.claim` AuditLog row with no actor (security review
2026-12-15).

Status changes happen only in invitations/services.py (check_in, mark_sent, revoke,
undo_checkin — each a conditional update + AuditLog row; register_attendee creates
self-service rows and promotes a claimed staff-created row). The admin form shows status read-only. Door staff need only the
`checkin_invitation` permission. The printed VIP list (`/staff/print/vips/`) stays
kind=vip only.

**Single-use check-in** (atomic, race-safe):
`UPDATE invitation SET status='checked_in', checked_in_at=now(), checked_in_by=?
 WHERE token=? AND status='sent'` — exactly one concurrent scan wins (rowcount 1); the other
sees "already checked in at HH:MM by X".

## OutboxEmail (core)

| Field | Notes |
|---|---|
| to_email, subject, body_text | plain text; Arabic body from content-ar.md |
| status | `queued` → `sent` \| `failed` |
| attempts, next_attempt_at, last_error | retry with backoff, max 5 attempts |

Delivery: Cloud Scheduler hits an authenticated endpoint → worker selects
`FOR UPDATE SKIP LOCKED` rows due for sending → SMTP via the organizer's mail domain.
Senders never send inline — they **insert a row**: VIP invitation confirmations/reminders, and
the registration manage-link email (only when the player provided an email).

## SiteConfig (core) — the phase switch

Singleton row: `vote_opens_at, vote_closes_at, registration_opens_at,
registration_closes_at, event_start_date, event_end_date, archived (bool)`, plus
`stream_url_1..3` (nullable). `current_phase()` derives the phase from now() vs. these fields
and is checked **in every form view** (GET shows closed-state message, POST returns 403).
Editable only in Django admin; every change audit-logged.

## TierStat (core)

Daily counters for the hero-3D outcome ("WebGL fallback rate", docs/frontend.md):
`day` (Asia/Riyadh), `outcome` (high/mid/low/fallback/reduced), `device` (mobile/desktop),
`count`. Unique (day, outcome, device); incremented race-safely (UPDATE +1, INSERT on first,
retry on unique conflict). **No PII, no visitor identifier** — nothing to purge, deleted
with the database at end of life.

## AuditLog (core)

`actor FK (nullable=system), action (slug), model, object_id, before JSON, after JSON,
created_at`. Written for: result entry/correction, ballot hold/invalidate, registration
remove/promote, invitation revoke/check-in reversal, SiteConfig changes, **every PII export**
(admin CSV `export.csv`, and every view of a printed list: `print.players`, `print.vips`).
Append-only: no update/delete paths in app code; excluded from admin editing.

## Retention

- Raw ballot `signals`: strip 14 days after the vote closes (keep status + hashes for audit)
  — `manage.py strip_vote_signals` (refuses earlier). What stays on a ballot after that, and
  after `purge_pii`: status, `ip_hash`, `ua_hash`, `token_hash`, `asn`, reasons. The hashes
  are HMACs keyed with `SIGNALS_SALT` (the token hash is a SHA-256 of a random token):
  **deleting `SIGNALS_SALT` at end of life is what makes them unlinkable**, and the privacy
  notice (S7-P2) words it that way («البصمات المتبقية»). Code, voting.md and this section
  agree; deleting the hashes earlier would break the one-ballot rule and the audit trail.
  `asn` is a network-operator number, not a person; the notice does not name it (owner /
  lawyer question).
- Player, Registration (PII fields), Invitation contacts, OutboxEmail: delete at the published
  retention deadline (30–90 days post-event, DEC-08). Keep: anonymized results (gamer tags
  only, if the privacy notice says so — DEC-08), Game, Match (winner names replaced per
  notice), AuditLog with actor=staff only.
- `purge_pii` also blanks the typed free text staff left in audit rows (`before`/`after` keys
  listed in `core/erasure.py` → `FREE_TEXT_AUDIT_KEYS`, today `reason`) and replaces every
  player's badge token; the audit row itself (action, model, object id, actor, time) stays.
  Outbox rows are deleted outright, failed ones included. An outbox email that reaches its
  final `failed` state loses its body at that moment (it holds a manage/badge link and a
  name); recipient, subject and `last_error` stay. The admin "retry" action can no longer
  resend such a row: `send_due` fails an empty-body row again instead of mailing it.
- **One person, on request:** `manage.py erase_person --phone | --player-id | --invitation-id
  [--yes]` (runbook: operations.md → Erasing one person). Same rules as `purge_pii`, for one
  person, in any phase and after the draw: Player anonymised (`player-<id>`, `purged-<id>`,
  no email, new badge and manage tokens); every Registration keeps its row and status but
  its gamer tag becomes `player-<id>`, so Match rows and brackets keep working (an active
  registration that is in no match is withdrawn first, so the waitlist moves up); invitations
  with the same normalised phone are scrubbed, their token replaced, unused ones revoked
  (checked-in ones keep their status); outbox rows to the person's addresses are deleted
  (on an address shared with another person only the rows that name this person or carry
  this person's badge token); registration attempts for their registrations or phone hash
  are deleted; typed reasons in their audit rows are blanked and their admin history
  anonymised. Exactly one new `person.erase` AuditLog row, ids and counts only (the seat
  release adds the usual `registration.withdraw` / `registration.promote` rows, which hold
  no personal data). Output never prints a name, phone or address.

