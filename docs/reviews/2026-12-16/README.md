# Review of 2026-12-16: the vote overhaul (PR #51) and the next round of work

> **لحسين:** هذا الفرع فيه شغلك في PR #51 مدموجًا مع `main` ومع تعديلات الخصوصية، والاختبارات كلها
> ناجحة. الفريق راجعه (مراجعة كود، أمان وخصوصية، جودة، تجربة مستخدم، بحث) والنتائج تحت.
> افتح Claude Code داخل المستودع واكتب: `/team كمّل مهام docs/reviews/2026-12-16/README.md`.
> الوكلاء والمهارات موجودة في `.claude/`، وتشغيل النسخة التجريبية في
> `scripts/review_demo/start.sh`.

Branch `review/vote-overhaul` = Hussein's `feat/vote-games-overhaul` (PR #51) + `origin/main` (the
2026-12-15 security gate) + `feat/privacy-erasure` (notice gate on the vote, `consent_at`,
`erase_person`). Not merged to `main`. Not deployed.

## State of the branch

- Merge conflicts in `voting/admin.py`, `voting/services.py`, `voting/views.py` were resolved by
  keeping both sides: main's choice check before Turnstile, the unsolved-ballot ceiling, the
  digit-length guard and `SupervisorSafeMixin`; PR #51's voter identity and team question.
  Voter name, phone and email are not in `supervisor_fields`, so the supervisor never sees them.
  The code reviewer and the security reviewer each checked the resolution independently: nothing
  was lost from either side.
- `voting/tests/test_security_2026_12_15.py` was updated to post a full voter identity (it
  pre-dated the identified ballot).
- Full suite green: 739 tests, `ruff check` and `ruff format --check` clean.
- New in the repo: `.claude/` (the standing team, see below) and `scripts/review_demo/`.

## Run it locally

```bash
cd frontend && npm ci && npm run build && cd ..      # once, for static/dist
./scripts/review_demo/start.sh                       # recreates 3 demo databases
```

| Phase | URL |
|---|---|
| Vote | http://127.0.0.1:8131 |
| Registration (one game full with a waitlist) | http://127.0.0.1:8132 |
| Event (brackets with results) | http://127.0.0.1:8133 |

Staff: `/staff/`, user `showcase`, password printed by the script (also in
`scripts/review_demo/admin-password.txt`, git-ignored). The review settings turn 2FA off and
treat the privacy notice as complete: local review only. Cookies are per host, not per port, so
use a separate browser profile (or a private window) per server when logged in. Stop with
`scripts/review_demo/stop.sh`.

## Decisions only the owner (Yousef) can take

1. **DEC-03: the identified vote.** Name, phone and email, one vote per person. The privacy
   reviewer's view: for an unverified, advisory vote one identifier is enough (phone, because its
   normalisation is strong), and the name is not needed. Keep all three, or reduce?
2. **Game artwork.** The 14 new card images are official publisher key art (Steam header size,
   460×215). This breaks `docs/frontend.md` ("no official art, logos or characters"), and
   `/credits/` still credits the old Pexels photos. Publisher terms (research below): EA bans
   its artwork on a tournament website; Nintendo bars game logos and images for promotion and
   bars sponsors; Call of Duty needs a licence for any tournament and players 18+; Riot and Capcom
   allow some use with conditions and a "not affiliated" line. Options: go back to IP-free images
   (and `default.jpg` where none exist yet), or obtain written permission.
3. **Which games stay on the ballot.** Smash Bros. (Nintendo rules) and Call of Duty (licence,
   18+) change the plan. Team titles (CS2, Dota 2, LoL, Overwatch 2, Valorant) are still described
   as «1v1 — 16 لاعبًا» in `docs/content-ar.md`.
4. **DEC-02 site name** («يوم» or «تجمع»): the new header puts it on every page.
5. Still open from before: DEC-01 dates and venue, DEC-04 domain, DEC-05 GCP billing, DEC-09
   under-18 policy, the privacy-notice placeholders.

## Work list, in order

Each item names the agent to give it to. Use one git worktree per agent working in parallel.
Every Arabic string added goes into `docs/content-ar.md` as `DRAFT — needs owner review`.

### A. Before PR #51 can merge (engineering-lead with backend-engineer; security-lead verifies)

1. **Vote blocking (high, security).** Today anyone can submit someone else's phone and email
   with an unsolved Turnstile: the ballot is HELD, but it still takes the unique slot, and the
   real person is refused forever (invalidating the squatter does not free it). Fix, already
   proven in a scratch copy by the security reviewer: make both partial unique constraints in
   `voting/models.py` apply only to live, solved ballots:
   `condition=~Q(voter_phone="") & Q(turnstile_passed=True) & ~Q(status="invalidated")`
   (same for email), with a new migration. In `BallotAdmin._bulk` (`voting/admin.py`) update and
   audit each row in its own `transaction.atomic()`, catch `IntegrityError`, skip that row and
   show a warning. Tests: unsolved squatter then real voter is counted; invalidated squatter
   then real voter is counted; a second live ballot with the same identity is still refused;
   the 8-thread race still stores one. Follow-up: `mark_counted` must not count a held ballot
   whose identity is already counted (or list duplicates in `vote_report`).
2. **Privacy notice text (high, privacy).** PRIVACY-S2-P3 still says the vote collects no
   personal data, and voters consent to that notice. Rewrite S2-P3 (fields, and that the chosen
   game is linked to the person), S3 (purpose: preventing repeat votes; not verified; not used
   for contact), S6 (admins only), S7 (retention of vote identity), S8-P3 (erasure covers the
   vote). Owner: content-lead with privacy-compliance and arabic-editor. `docs/product.md` data
   inventory too.
3. **`erase_person` covers ballots (medium).** Add `--email`; match ballots on the normalised
   phone and on the email with the form's IDNA/lower-case rule; a ballot alone is not "nothing
   found"; blank `voter_name`, `voter_phone`, `voter_email`, keep status, choices, team answer,
   hashes and `created_at` (the tally must not change); add counts and ids to the report and
   the `person.erase` audit row. Test it.
4. **Retention (privacy, owner to confirm).** Suggested: `strip_vote_signals` (14 days after
   the vote closes) also blanks the three identity fields; the one-vote rule no longer matters
   then.
5. **Docs that still describe the anonymous vote** (CLAUDE.md rules 3 and 4): `docs/testing.md`
   rows for one vote per phone/email, normalisation and the team question (tests exist in
   `voting/tests/test_voting.py`); `docs/voting.md` "one ballot per browser" and the check order
   (code: ticks → cookie → voter details → Turnstile → insert); `docs/routes.md`;
   `docs/product.md` (actors, data inventory); `docs/architecture.md`; `docs/content-ar.md`
   GAME-PUBGM row and the seed-game list; `seed_demo.py` comments ("PS5/PC only" next to Switch,
   the unverified "Esports World Cup" claim).
6. **Smaller code items.** Test that a bad phone with valid ticks does not spend Turnstile;
   make `CHOICES_PER_BALLOT` a constant 1 (or check it at start-up), because the page only
   renders radios; admin filter or `vote_report` lines for `has_team` / `team_size`; stray colon
   in «هل لديك فريق؟:»; focus the game grid when the missing game is the first error; mark the
   team-size select required when «نعم» is chosen.
7. **Owner choice: the "already voted" page reveals whether a phone or email has voted.** After
   fix 1 only solved probes see it. Option: show the normal success page for a phone/email
   duplicate and keep VOTE_DUP for a reused browser token. Trade-off: a blocked person gets no
   sign.

### B. Defects found by QA (engineering-lead; qa-engineer re-tests)

1. Site configuration admin accepts impossible phase dates (close before open, overlapping
   phases) and says "changed successfully". Add `clean()` validation on `SiteConfig`.
2. A full game shows «المقاعد: 0» with «سجّل الآن» and no word about the waitlist; SEATS-FULL
   exists in content-ar.md but is unused.
3. Door look-up rejects a pasted badge link `/invite/<token>/badge/` (it reads `badge` as the
   token). Players cannot be found at the door by name or gamer tag.
4. Vote grid at 360–390 px: the radio dot covers the Arabic game name; the platform chip covers
   the English title.
5. Referee changing a winner in the admin sees "Result corrections are admin-only." and a
   green "changed successfully" at the same time; nothing changes. The winner list shows all 47
   players of all games.
6. Manage page: the badge link is plain text (`templates/registration/manage.html:48` has
   `btn` without `btn-primary`); withdraw confirmation has no cancel link.
7. Wrong text per phase on home: «ثلاث بطولات» above 14 cards each «المقاعد: 16»; the countdown
   and the player pitch still show during the event; "seats" means total on home and remaining
   on /register/.
8. Opening registration with no confirmed game: empty /register/ and 14 links that 404.
9. The draw has no UI (`manage.py draw_bracket <slug>` only, and it is missing from
   `docs/operations.md`). Admin search by a local `05…` phone finds nothing.
10. Duplicate gamer tag in one game is accepted; a player who lost the manage link has no
    contact to recover it.

### C. Professional finish, to the level of the owner's reference (design-lead with frontend-engineer)

Spec: [design-spec.md](design-spec.md). Section 5 is the priority list. P1 is about two days
of front-end work plus half a day of back-end:

- one site header with navigation on every public page (today inner pages show only a logo
  and an English tag), page heads, wide pages;
- one card layout with state chips and a seats/matches meter (vote, register, bracket overview,
  home);
- vote page: clear selection mark instead of white radio circles, a summary of the chosen game
  next to the form (sticky bar on phones), the done page names the game, results as bars;
- home: remove the «01 ·» section numerals and big prize numerals, intentional empty states
  for the countdown and schedule, hide the `#` social icons;
- staff area: Arabic and on-brand (`USE_I18N = True`, Arabic login, admin colour stylesheet,
  a staff home with the phase, counts and next actions, grouped and Arabic model names; the
  exact templates to override are in §4). Run the full suite after switching i18n on.
- input borders up to 3:1 contrast.

The reference site was used for structure and level of finish only. Do not copy its assets,
colours, logo or text; ours keeps the identity in `docs/frontend.md` and the softer cyan the
owner asked for on 2026-12-15. `docs/frontend.md` still prescribes the «01 · TOURNAMENTS»
numbering: update it in the same change.

### D. Worth building after A–C (research, ranked)

1. Player check-in before round 1: no-shows free their seat for the waitlist before the draw
   (Battlefy and Toornament both do this; fits the "arrive 15 minutes early" rule). M.
2. A "not affiliated with or endorsed by …" line in the footer and per game card, plus the age
   rating per game. S.
3. Staff page with live check-in and no-show counts. S.
4. A short post-event feedback form linked from the manage link or badge (own purpose in the
   notice). S–M.
5. Explicit match states on the bracket (waiting, ready, running, completed). S.

Admin theme: if one is ever wanted, django-jazzmin (MIT, Arabic locale, RTL support claimed in
its 2026-12-03 changes, not checked in a browser) is the lowest-risk option; the spec above
reaches the goal without a new dependency.

Legal points that could block launch: PDPL notice duties (controller identity and contact,
purpose, mandatory/optional fields, recipients, retention, withdrawal of consent; guardian
consent for minors); event permit position to be confirmed with the Saudi Esports Federation
(no primary source found); Valve's Limited Game Tournament License for CS2; Blizzard's
community licence; Epic, Bandai Namco, Arc System Works and SNK not verified. Sources:
sdaia.gov.sa (PDPL and Implementing Regulation), each publisher's own guidelines page.

## The team in `.claude/`

The same 27 agents and 4 skills that produced this review, copied into the repository so any
Claude Code session in this repo has them:

- `/team <goal>`: the project-manager plans, gives each part to a lead (engineering, security,
  design, content), the lead assigns specialists and checks every result.
- `/team-retro <name>` after a piece of work; `/team-train` monthly.
- Rules every agent follows: `.claude/skills/team-playbook/SKILL.md`; who does what:
  `.claude/team/ROSTER.md`; lessons: `.claude/team/LESSONS.md`; guide in Arabic:
  `.claude/team/GUIDE.md`.
- Agent memory stays on each person's machine (`~/.claude/agent-memory/<name>/`), so it starts
  empty on a new machine; the shared lessons travel with the repo.
- Changes to agents or lessons go through a PR like any other change.

Ground rules the team keeps here: no push to `main`, no deploy, no deletion and nothing
published without the owner's yes; tests that fail without the fix; look at every visual change
in a real browser at 390 and 1440 px; never invent facts; this repository is public, so no
secrets, prices or personal data in it.
