# Product Brief — E-SPORTS 2 Website

Last updated: 2026-12-20 (vote rules, actors and data inventory for the identified ballot). Open decisions are tracked as DEC-xx in `docs/plan.md`.

## 1. The event (FACTS)

- Name/branding: تجمع الرياضات الإلكترونية – Arab Open University ("E-SPORTS 2").
  The public site title keeps the prototype's name: **يوم الرياضات الإلكترونية** unless the
  owner renames it (DEC-02).
- Organizer: Your Vision KSA. Venue: Arab Open University, Riyadh (finals day); first two
  days possibly at an external venue or online with streams.
- Date: late November or early December 2026 — **not final** (DEC-01). Planning assumes
  Nov 26–28; later dates add slack.
- Format: **3 games**, each a **1v1 single-elimination** bracket of **16 players**
  (15 matches per game, 45 total), over **3 days**, finals at the university.
- Candidate games include Rocket League, FIFA (EA Sports FC), Call of Duty; the final list is
  decided by the **public vote** (candidate list: DEC-03). Permits for the chosen games are
  obtained after the vote closes.
- Saudi Esports Federation involvement planned; VIP invitations will be sent.
- Sponsorship tiers (offline sales, no online payment): Diamond · Gold · Silver ·
  Participant. Prices are commercial information kept by the organizer, not in this
  repository (the site never shows them).
- One edition only. No reuse for future events. Planned end of life (see docs/operations.md).

## 1b. Design and prototype status

- `reference/prototype.html` is the **content reference only**: its Arabic text and event
  information (extracted verbatim into docs/content-ar.md). **Do not copy its code, colors,
  fonts or layout** — its visual design is no longer the reference.
- The visual design comes from a new **/design artifact (DEC-15, pending)**; once produced,
  it becomes the design reference and docs/frontend.md records its tokens, fonts and 3D specs.
- Fixed product requirements regardless of design: **Arabic-first RTL · gaming style ·
  interactive 3D scenes.** (This replaces the earlier locked constraint "keep the prototype's
  visual identity".)

## 2. Actors

| Actor | Access | What they do |
|---|---|---|
| Visitor | public | Browse content, watch streams, view brackets |
| Voter | public; typed name, phone and email (declared, not verified) + signed browser token | Cast one ballot for one game and answer the team question. One vote per person and per browser. The identified ballot awaits owner sign-off (DEC-03) |
| Player | public + secret manage link | Register for exactly one tournament, view status, withdraw |
| Admin | staff login + 2FA | Everything: config, exports, invalidations, invitations |
| Referee | staff login + 2FA | Enter and correct match results |
| Door staff | staff login + 2FA | Scan VIP QR codes, check guests in |
| Supervisor | staff login + 2FA | Watch only (added 2026-12-15): see who registered, the vote, the bracket, the invitations and the audit log in the Django admin. Changes nothing. Sees **no contact details**: no phone, email, manage/badge/invitation token or link |

The **supervisor** is the owner-safe way to let a colleague watch the event without being an
admin. The group holds only `view_*` permissions (`manage.py setup_roles`); the admin classes
hide contact details and credentials from every non-superuser and remove every action and
export, so the rule does not depend on which permissions the group is later given. A
supervisor never has `/staff/results/`, `/staff/checkin/`, `/staff/print/players/` or
`/staff/print/vips/`. Contact details stay admin-only (CLAUDE.md rule 7).

**No player or voter accounts.** Players are identified by a secret link. A voter has no
account: a signed browser token limits each browser to one ballot, and the name, phone and
email typed on the form limit each person to one. Those three are declared, not verified (no
OTP, no email link), which is why the vote stays advisory (docs/voting.md).

## 3. Scope (owner's decisions, 2026-10)

BUILD: public voting · registration with seat cap · waitlist · live bracket · result entry ·
VIP invitations with QR check-in · VIP confirmation/reminder emails · content pages ·
attendance badges (owner request 2026-12-09): visitors and booth exhibitors self-register
at /attend/ for a QR entry badge, confirmed by email (SMS pending DEC-18).

NOT BUILT: content admin/CMS (content edited in code) · player notifications beyond the
registration-confirmation page and manage link · payments · player accounts · English version
· native app · self-hosted streaming (links/embeds only) · remote check-in or self-reported
results (assumed; DEC-10 if online play changes this).

## 4. Site phases

The site moves through phases, switched by configured datetimes (Asia/Riyadh) and **enforced
server-side on every request** (see docs/data-model.md → Phase).

1. **pre** — teaser content; vote announced.
2. **vote** — ballot open. Live tally hidden.
3. **permits** — vote closed; counted + held totals published; "registration opens on …".
4. **registration** — per-game registration with seat cap + waitlist.
5. **event** — registration closed; brackets live; check-in active; stream links shown.
6. **archive** — frozen results, winners, sponsors; all forms disabled; PII deleted after the
   retention period.

Phases are strictly sequential; their busy windows never overlap (this is a core architecture
assumption).

## 5. Product rules

- **One tournament per player** (changed 2026-10-20 from "max 2"). Enforced by a database
  constraint: one active registration per player across all games.
- Seats: 16 per game. First come, first served; **no overbooking ever**.
- Waitlist: FIFO per game, promoted automatically on withdrawal/removal. Cap per game:
  suggested 8 (DEC-07).
- Vote: open to everyone, **advisory** result. One game per ballot. The voter types name,
  phone and email and answers «هل لديك فريق؟» (yes: team size 2–5); one vote per person
  (a second solved ballot with the same phone or email is refused; an unsolved one is stored
  held and sees the normal success page) and one per browser. The identity
  is **not verified**. The identified ballot is pending owner sign-off (DEC-03). Anti-abuse
  per docs/voting.md. Counting rules published before the vote opens.
- Event rules shown on site (keep Arabic text verbatim from docs/content-ar.md): arrive 15
  minutes before your match or forfeit · referee decisions final · players may bring their own
  controller/headset · sportsmanship required; abuse = disqualification · no cheating tools.
  (The old "max two tournaments" rule text must be REPLACED — see content-ar.md.)
- VIP QR: unguessable single-use token; door staff see the guest's name for an ID check.
- Spectator zones (free play, VR, retro, exhibits) are content-only — no booking system.

## 6. Personal data (PDPL)

- Collected: player full name, Saudi phone, per-game player ID(s), optional email; VIP name +
  contact; attendance registrants (visitor/booth, 2026-12-09): name, Saudi phone, email,
  org/booth name; voter signal hashes (HMAC of IP/UA — never raw). **No national/iqama ID** (A6).
- Voters (identified ballot, 2026-12-16, pending DEC-03): full name, Saudi phone, email, the
  required consent tick, «هل لديك فريق؟» and, on yes, the team size (2–5). All stored on the
  `Ballot` row together with the chosen game (`BallotChoice`), so the choice is linked to the
  person until the identity is wiped. Also on the row: token/IP/UA hashes, the ASN, a
  `signals` JSON (held reason only), status, Turnstile result, `created_at`. No separate
  consent timestamp (unlike `Player.consent_at` / `Invitation.consent_at`).
  - Purpose: at most one counted vote per phone and per email (partial unique constraints on
    live, solved ballots, plus the identity lock — docs/voting.md). Neither is verified (no
    OTP, no email link) and nothing is sent to the voter; the vote stays advisory. The team
    answer feeds the organisers' planning. The consent tick uses its own label, VOTE-CONSENT
    (one stated purpose), not REG-CONSENT.
  - Who sees it: name, phone, email and the team answer are superuser-only in the admin;
    the supervisor sees status, reasons, timestamps and choices (`SupervisorSafeMixin`). No
    ballot export.
  - Retention today: `strip_vote_signals` nulls `signals` 14 days after close; `purge_pii`
    blanks name, phone and email at the end-of-life deadline (the same as players); choices,
    team answer, status and hashes stay, and the keyed hashes become unlinkable when
    `SIGNALS_SALT` is deleted. Open: blank the identity 14 days after close instead (A4,
    owner decision).
  - Erasure of one voter: `erase_person --phone` / `--email` blanks the three identity fields
    on the person's ballots and keeps the tally (docs/operations.md). Privacy notice rows
    S2-P3, S3-P4, S6-P3, S7-P2, S7-P4, S8-P4 and VOTE-CONSENT describe all of this (DRAFT).
- Exact registration fields: DEC-08. Under-18 policy and guardian consent: DEC-09.
- Controller (Your Vision vs. university): UNKNOWN — being confirmed. Privacy notice +
  retention period (suggest 30–90 days post-event) must be live before registration opens.
- Data residency: probably not required; hosting in GCP me-central2 (Dammah/Dammam, KSA)
  hedges it either way. See docs/architecture.md → Hosting.

## 7. Standing assumptions (from the architecture review)

| ID | Assumption | Status |
|---|---|---|
| A5 | No payments | Assumed (DEC pending with owner) |
| A6 | No national/iqama ID collected | Assumed |
| A7 | Peak concurrency low thousands, mostly cached reads | Assumed |
| A9 | Streams hosted externally, linked/embedded only | Assumed |
| A10 | Arabic only at launch | Confirmed |
| — | Vote is advisory | Confirmed 2026-10 |
| — | Team: 2–4 people, Python basics, new to Django, no DevOps | Confirmed |
| — | Small budget; no idle cloud cost; credits available (GCP trial, sccc) | Confirmed |

## 8. Known conflicts to keep in mind

- The prototype page describes 4 tournaments / 1 day / 32 seats. That content is a **template**;
  the real event is 3 games / 1v1 / 16 seats / 3 days. Every prototype string that encodes the
  old format is marked REPLACE in docs/content-ar.md.
- The vote decides the games, so game names on registration/bracket pages must come from the
  database (confirmed games), never hardcoded.
