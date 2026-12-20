# Voting — Anti-Abuse Specification

Security-critical. The vote is **open to everyone, unverified, and advisory**. The owner
accepted the residual risk below. Goal: make casual and scripted abuse expensive and
detectable, never claim it is a verified election.

**The ballot is identified (2026-12-16, Hussein; pending owner sign-off, DEC-03).** The voter
enters name, phone and email, picks **one** game and answers the team question. The identity
is declared, not verified: there is no OTP and no email link, so anyone can type another
person's phone or email (see Residual risk). If the owner reduces the fields, the sections
"One vote per person", "Process rules" and "Privacy" change with it.

What the ballot holds, by form (`voting/forms.py` `VoterForm`, `voting/models.py` `Ballot`):

| Field | Rule |
|---|---|
| Game | exactly `CHOICES_PER_BALLOT` games, fixed at 1 because the page renders radio buttons; a system check refuses another value |
| `full_name` | required, at most 120 characters |
| `phone` | required; normalized by registration's `normalize_phone` to `+9665XXXXXXXX` (`clean_phone`) |
| `email` | required; domain IDNA-encoded and lower-cased, local part as typed (`clean_email`) |
| consent | required checkbox; not stored on the ballot |
| team question | «هل لديك فريق؟», stored as `Ballot.has_team`; on yes the size 2–5 is required (`team_size`); a size sent with no is discarded (`clean`). Planning data: `purge_pii` leaves both fields |

## Ballot flow

1. GET `/vote/`: while the privacy notice still has [placeholders] (`manage.py
   check_privacy`), show the closed page (PHASE-SOON) and set nothing — the vote stores
   hashed network and browser data, so it is not collected under an unfinished notice
   (privacy review 2026-12-15). Otherwise, if the browser has no voter-token cookie, generate one (128-bit random),
   set as a **signed, HttpOnly, Secure, SameSite=Lax cookie** (Django signing), expiry =
   14 days — covers the ≤7-day window plus margin (`COOKIE_MAX_AGE` in voting/views.py;
   the privacy notice states the same 14 days). Render the form: the candidate games as
   radio buttons, the voter details, the team question and the Turnstile widget.
2. POST: verify in this order, cheapest first (`vote` in voting/views.py):
   a. phase == vote and the privacy notice is complete (else 403 and the closed page —
      `core.privacy.notice_complete()`, the same gate as `/register/` and `/attend/`);
   b. ticks: exactly one candidate game — checked **before** anything else is spent, so a
      wrong number of ticks never burns the visitor's solved challenge
      (`services.validate_choices`, called from the view; review 2026-12-15). A choice
      value that is not a plain number of at most 9 digits is ignored like any other
      invalid choice, never an error. On failure: 400, the form again with what the
      visitor typed and ticked;
   c. voter token present and signature valid (else re-issue the cookie and ask to resend —
      one retry; the ticks and typed details are kept, so the visitor only presses send);
   d. voter details (`VoterForm`: name, phone, email, consent, team question). A typo in the
      phone or email gets a 400 with the error under its own field, **before** Turnstile, so
      it does not burn the challenge either;
   e. **Turnstile server-side verification** (siteverify call, ~1s budget, 2s timeout);
   f. `services.cast_ballot`: per-network lock, unsolved-ballot ceiling, classification, then
      the insert in one transaction. An IntegrityError on the unique `token_hash`, the
      phone or the email (see "One vote per person") becomes `AlreadyVoted` and the
      friendly "already voted" page (VOTE-DUP). The same page appears for all three, so a
      duplicate phone or email also looks like "you have voted". Whether that stays is an
      open owner decision (review 2026-12-16, A7): the page tells a visitor who solved the
      challenge that a given phone or email has voted. The alternative is the ordinary success
      page for a phone or email duplicate, and VOTE-DUP only for a reused browser token; the
      cost is that a blocked person gets no sign.
3. Classification (synchronous, cheap checks only) sets status `counted` or `held`:

| Signal | Action |
|---|---|
| Turnstile failed / timeout / unreachable | **held** (never reject — except keep the error page honest: "تم استلام صوتك وسيُراجع") |
| ASN in datacenter/hosting/VPN list (static list shipped in repo, updatable) | held |
| > N ballots from same `ip_hash` in 1 h (default N=5 — campus/carrier NAT means SOFT handling: hold, don't block) | held |
| > M ballots from same `ua_hash`+`ip_hash` in 10 min (default M=3) | held |
| A **counted** ballot already has the same non-blank phone or email (email compared with `Lower`), checked inside `cast_ballot`'s transaction | held, reason `identity_counted`; the voter sees the normal success page |

`ip_hash` is the HMAC of the client **network** (the address for IPv4 / IPv4-mapped, the
/64 for IPv6 — core.security.network_key), so rotating IPv6 addresses inside one line does
not reset the counts. The two burst counts include **only ballots that passed Turnstile**
(an unsolved ballot is already held for that reason and must not push real voters on the
same NAT into held), and classification runs inside the ballot's transaction after a
per-network advisory lock, so a parallel wave cannot all pass (security assessment
2026-11-19, YV-07/YV-34/YV-35). The ASN comes from the `X-Client-ASN` header set by a
Cloudflare Transform Rule and is trusted only on requests carrying the origin-shield token
(YV-39; docs/operations.md → Cloudflare checklist 5b).

**Unsolved-ballot ceiling** (review 2026-12-15). Unsolved ballots are held and left out of
the burst counts, so without a limit of their own a loop of GET + POST with an empty
Turnstile token stored one held ballot per round, forever. `cast_ballot` now counts the
network's stored ballots with `turnstile_passed = false` in the last hour, inside the same
transaction and per-network lock as the classification; at `VOTE_UNSOLVED_PER_NETWORK_HOUR`
(default 30, env override) it stores nothing, logs one WARNING without any identifier, and
the view answers with the ordinary VOTE-DONE page, so the visitor (or script) learns
nothing. The key is the same `network_hash` as every other limit — never a raw IP. It is
counted **in the database**, like the burst counts and registration's limits (exact, shared
by every instance, indexed `ip_hash`), not in the per-process cache that `/attend/` and the
beacon use: this is a vote-integrity limit, and a per-process counter would be multiplied
by the number of workers and reset on every restart. Solved ballots are never affected.
The default is sized so a campus NAT riding out a short Turnstile outage (every ballot
unsolved) is not cut off after a handful; lower it if abuse shows up, raise it if
`vote_report` shows real voters landing in "turnstile" held.
| > `VOTE_UNSOLVED_PER_NETWORK_HOUR` (default 30) **stored** ballots from the same network in 1 h that did not pass Turnstile | **nothing is stored**; the visitor sees the same success page |
| Proof-of-work token missing/invalid (if enabled, see below) | held |
| Everything clean | counted |

`held` is a review bucket, not a rejection: the voter sees the same success page. Staff can
move held→counted or →invalidated in admin (bulk actions, each audit-logged; rules under
"One vote per person"). Held and invalidated ballots are not in the tally. A held ballot
that passed Turnstile keeps its person's slot; an unsolved one does not.

## One vote per person

Three keys, all enforced by the database so a race cannot slip a duplicate through
(`Ballot.Meta.constraints`, voting/models.py; migration 0005):

| Key | Constraint | Applies to |
|---|---|---|
| Browser | `token_hash` unique (the HMAC of the signed cookie token) | every ballot, whatever its status |
| Phone | `uniq_ballot_voter_phone`, unique on `voter_phone` | **live, solved** ballots only |
| Email | `uniq_ballot_voter_email`, unique on `Lower(voter_email)` | **live, solved** ballots only |

"Live, solved" is one condition, the same for phone and email: the value is non-blank AND
`turnstile_passed` is true AND `status` is not `invalidated`. The phone is compared as
normalized by `normalize_phone`. The email is compared without case, because the form lowers
only the domain and keeps the local part as typed.

Why only live, solved ballots (review 2026-12-16, A1). Before this rule an unsolved ballot was
held, but it still took the unique slot. Anyone could post someone else's phone and email
with an empty Turnstile token, and the real person was then refused for good, because
invalidating the squatter did not free the slot. Now:

| Ballot | Takes the person's slot? |
|---|---|
| Counted, solved | yes |
| Held, solved (datacenter, burst) | yes |
| Held, unsolved (reason `turnstile`) | no: the real person can still vote |
| Invalidated | no: invalidating a squatter frees the slot |
| Blank phone or email (ballots cast before the identity fields, or erased) | exempt |

The browser key is unchanged and still covers unsolved ballots: a browser whose first ballot
was stored unsolved gets the "already voted" page on its next try until its 14-day cookie
is cleared or expires.

Admin rules (`BallotAdmin`, voting/admin.py). The bulk actions count, hold and invalidate each
ballot in its own transaction, update and audit it separately, and skip a ballot whose
change would clash with another ballot that already holds the phone or email (for example
reinstating an invalidated ballot whose phone has voted since), with one warning that names
the ballot ids. "Mark counted" also refuses a ballot whose phone or email already belongs to a
counted ballot. The constraints do not see an unsolved ballot, so a counted unsolved ballot
(one that staff counted) is outside them. `cast_ballot` closes that gap: if a counted ballot
already has the same non-blank phone or email, the new ballot is stored held with reason
`identity_counted` instead of counted.

Both writers take the same per-person lock first (`services.lock_identity`: a Postgres
advisory lock on the phone and one on the lower-cased email, in ascending key order), then run
the counted-twin check, then write; the admin also re-reads the row after the lock. So a
voter and a staff member, two staff members, or two voters can never both pass the check for
one person, and there is at most one counted ballot per phone and per email.

Staff moves keep the reasons straight: holding a ballot sets `held_reason` to `staff_review`
(a ballot that was already held keeps its original reason); counting keeps `held_reason` as
the history of why it was held; leaving `invalidated` clears `invalidated_reason` and
`invalidated_by`. The audit rows keep every move.

## Rate limiting (defense in depth)

- **Edge (Cloudflare rules):** `/vote/` POST: max 10/min per IP; challenge above that.
  `/staff/` login: 5/min per IP.
- **App:** the per-ip_hash counters above (plain SQL count on an indexed column — no Redis);
  the staff login has its own failure throttle (core/staff_login.py).

## Optional proof-of-work (enable only if abuse observed)

A small JS computation (e.g. find a nonce such that SHA-256(server_challenge+nonce) has k
leading zero bits, k≈18 → ~1 s on a phone) submitted with the form, verified server-side.
Ship behind a settings flag, default OFF. It raises the cost of mass scripting; it is not a
substitute for Turnstile.

## Burst detection (during the window)

Staff/ops checks, run as admin-visible queries or a management command (`manage.py vote_report`),
at least twice daily during the vote:
- ballots per hour (total, counted, held) — the **held share** is the headline metric
  (alert if > 20%);
- top 20 `ip_hash` by ballot count; top ASNs; counted-ballot timing histogram (bot bursts are
  spiky and uniform);
- choice distribution shifts correlated with bursts.
Staff can invalidate a cluster (by ip_hash/ASN/time slice) via a bulk admin action; every
invalidation records reason + actor.

## Process rules (owner commitments)

1. **Publish the counting rules on `/vote/` BEFORE opening**: one vote per person (the form
   asks name, phone and email; a second solved ballot with the same phone or email is
   refused, an unsolved one is stored held and sees the normal success page, and a second
   ballot from the same browser is refused too); automated or suspicious ballots
   are held and may be excluded; the organizer's decision is final; the result is advisory
   input to game selection. (Arabic text: content-ar.md → VOTE-RULES, DRAFT; it already says
   one vote per person.)
2. **Hide the live tally** during the window. Publish counted + held totals after close.
3. Keep the window short (≤ 7 days).
4. The vote's open/close datetimes are fixed in SiteConfig before opening and not extended
   mid-window except by published announcement.

## Privacy

What a ballot stores:

| Data | Kind | Leaves the database by |
|---|---|---|
| `voter_name`, `voter_phone`, `voter_email` | personal data, as typed (normalized) | `purge_pii` (everyone); `erase_person` (one person, `--phone` or `--email`). **Retention before the purge is an open owner decision** (review 2026-12-16, A4); the suggestion is that `strip_vote_signals` also blanks them 14 days after close, which would also end the one-vote rule at that point. Today they stay until `purge_pii` |
| `has_team`, `team_size` | planning data | neither command; they stay |
| `ip_hash`, `ua_hash`, `token_hash`, `asn` | HMAC hashes and an ASN | neither command; they stay until `SIGNALS_SALT` is deleted (see below) |
| `signals` | review heuristics | `strip_vote_signals`, `purge_pii` |
| status, choices, reasons, `created_at` | the count | stay |

`erase_person` blanks the three voter fields of the matching ballots and keeps status, choices,
the team answer, the hashes and `created_at`, so the tally does not change. Admins see the
voter fields (and can search by them); the supervisor does not (`supervisor_fields`,
voting/admin.py). The consent checkbox is required on the form but the ballot does not store
when it was ticked.

The privacy notice (core/content.py, `PRIVACY_SECTIONS`) still says the vote asks for no
personal data. It has to match this table before the vote opens; the content team is rewriting
it (review 2026-12-16, A2).

Rules for the hashes and cookies:

- Store only `HMAC-SHA256(value, SIGNALS_SALT)` of IP and UA. `SIGNALS_SALT` is a secret env
  var, generated once, **deleted at end of life** (making hashes permanently unlinkable).
- No cookies on the cached public pages; the voter cookie is set only by `/vote/`.
- Strip the `signals` JSON 14 days after close (keep status, hashes, reasons for audit).
  The kept hashes (`ip_hash`, `ua_hash`, `token_hash`) and `asn` are not deleted by the
  strip or by `purge_pii`: they stay until `SIGNALS_SALT` is deleted at end of life, which is
  what unlinks them (data-model.md → Retention). The privacy notice says that in S7-P2
  (rewritten 2026-12-20, task A2: the old «نحذف البيانات المؤقتة … بعد 14 يومًا» sentence was
  dropped because `signals` only holds a copy of `held_reason`; the row now says the hashes
  stay until the key is deleted and the ASN stays after that). The voter cookie's
  `token_hash` is plain SHA-256, not keyed, so the notice does not call it «بمفتاح سرّي».
- The vote data handling is stated in the privacy notice: S2-P3, S3-P4, S6-P3, S7-P2, S7-P4,
  S8-P4 and VOTE-CONSENT (all DRAFT — needs owner review).

## Residual risk (accepted by owner, 2026-10; identified-ballot items added 2026-12-16)

- Residential-proxy networks + paid challenge-solving can cast **thousands of
  legitimate-looking votes**; this design detects bursts and datacenter origins, not that.
- Ordinary users can vote a few times (clear cookies, second device/browser), as long as each
  ballot carries a different valid phone and a different email.
- **The identity is declared, not verified.** Nothing proves the phone or email belongs to
  the person who typed it. Anyone who knows or guesses another person's phone and email can
  type them and solve Turnstile. What the one-vote-per-person rule stops: the same phone or
  email voting twice; a second ballot from a browser; a visitor who never solves Turnstile
  taking a real person's slot (A1). What it does not stop: a solved ballot typed with
  someone else's phone and email, which then makes the real person's own ballot hit the
  "already voted" page until staff invalidate the first one; or one person casting many
  ballots with invented phones and emails. The phone must be a valid Saudi mobile number and
  the email only has to look like one. The email limit is also weak in itself: plus-addressing
  (`name+1@gmail.com`) and Gmail's ignored dots deliver to one inbox under many spellings, and
  the rule compares the typed spelling (case-blind). The phone is the stronger limit.
- The "already voted" page tells a visitor who solved the challenge that a phone or email has
  voted (open decision, A7, above).
- **Organized real-person campaigns are indistinguishable from popularity** — arguably
  legitimate for an advisory vote.
- Therefore: the result is a **credible popularity signal, not a defensible binding election**.
  If the organizers or the Federation later declare it binding, identity verification (phone
  OTP or university email) must be added **before the vote opens** — ballots cannot be
  verified retroactively. That decision is closed once the vote opens.

## Ops checklist for the vote window

- [ ] Counting rules published on `/vote/`
- [ ] `python manage.py check_privacy` prints "complete" (otherwise `/vote/` shows the closed page and the home page hides the vote buttons)
- [ ] Turnstile keys set (prod site key, not test keys)
- [ ] Edge rate rules active; `/vote/` confirmed BYPASS in cache (check response headers)
- [ ] held-share alert threshold configured; `vote_report` scheduled twice daily
- [ ] SiteConfig datetimes verified in Asia/Riyadh **and** rendered correctly on the page
- [ ] min-instances=1 for the first 24 h; DB connections dashboard open at launch hour
- [ ] Rehearsed: cast ballot, duplicate ballot (same browser, same phone, same email), held ballot (via VPN), bulk invalidate on staging data
