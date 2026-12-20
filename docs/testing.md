# Testing — Required Critical Tests

The rules below are the reason this project has a backend at all. **A feature touching them is
not done until its tests pass.** Framework: pytest + pytest-django against **real PostgreSQL**
(not SQLite — the partial unique indexes and `FOR UPDATE` semantics must be the real thing).

Concurrency tests use `@pytest.mark.concurrency`, `transaction=True`, and two threads with
separate DB connections, synchronized with a barrier so both hit the critical section together.
Pattern: thread A and B both call the service function; join; assert invariants on the final DB
state. Flaky-proof by asserting invariants, not orderings.

## Voting

| Test | Assert |
|---|---|
| `test_one_ballot_per_token` | second ballot with same token → IntegrityError handled → "already voted" page; ballot count for token == 1 |
| `test_ballot_choice_count_enforced` | fewer/more than CHOICES_PER_BALLOT choices → form error, no ballot row |
| `test_choice_must_be_candidate_game` | confirmed/cancelled game id in choices → rejected |
| `test_turnstile_fail_goes_to_held` | mocked siteverify failure/timeout → ballot saved, `status=held`, voter sees success page |
| `test_datacenter_asn_held` | ASN in the list → held |
| `test_ip_burst_held` | 6th ballot within 1 h same ip_hash → held; first 5 counted |
| `test_vote_phase_gate` | POST before open / after close → 403, no row — **even with valid token + Turnstile** |
| `test_no_raw_ip_stored` | after a ballot, no column anywhere contains the request IP string |
| `test_bulk_invalidate_audited` | admin bulk action → statuses changed + one AuditLog row per ballot with actor + reason |

### Voting: the identified vote (2026-12-16)

One vote per email and per phone, the voter details and the team question exist since the
vote overhaul (PR #51). The rule that the vote is identified at all, and which of name, phone
and email it keeps, is **pending owner sign-off (DEC-03)**; so are the rows marked so below.
These rows are in `voting/tests/test_voting.py`.

| Test | Assert |
|---|---|
| `test_one_ballot_per_email_case_insensitive` | same email in another letter case from a second token → `AlreadyVoted`, one ballot — pending owner sign-off (DEC-03) |
| `test_one_ballot_per_phone` | same normalised phone from a second token → `AlreadyVoted`, one ballot — pending owner sign-off (DEC-03) |
| `test_vote_view_end_to_end` | cookie GET then POST → counted ballot; phone stored as `+9665…`, email domain lower-cased, name stored; second POST from the same browser → still one ballot |
| `test_vote_view_requires_voter_details` | POST without name, phone, email or consent → 400, no ballot |
| `test_vote_view_shows_field_errors_in_arabic` | wrong phone and wrong email → 400 with `ERR_PHONE_INVALID` and `ERR_EMAIL_INVALID` in the page, the typed name still shown, no ballot |
| `test_vote_view_rejects_second_vote_same_email` | a second browser with the same email (other phone) sees the already-voted page, still one ballot — pending owner sign-off (DEC-03) |
| `test_team_question_required` | no answer → 400; «نعم» without size → 400; size 6 → 400; «نعم» with size 3 → stored `has_team=True`, `team_size=3` |
| `test_team_answer_no_clears_size` | «لا» with a stray size → stored `has_team=False`, `team_size=None` |

### Voting: blocking and the one-vote rule after the 2026-12-16 review (A1)

`voting/tests/test_vote_blocking.py`. Turnstile is switched on in these tests and only the
token `solved` passes; the view, form and database are real. Each fails when the matching
part of the fix is removed (mutation table in the review report). The behaviour is pending
owner sign-off (DEC-03), like the identified vote itself.

| Test | Assert |
|---|---|
| `test_unsolved_squatter_does_not_lock_the_real_voter_out` (6 cases: same spelling, spaced phone and local-part case, Arabic digits and upper-case domain, full-width domain, only the phone shared, only the email shared) | an unsolved ballot with someone's phone and email is stored HELD; the real voter from another network with a solved challenge sees the success page (not VOTE-DUP) and is COUNTED |
| `test_a_solved_ballot_that_comes_after_an_unsolved_one_is_not_hidden_by_it` | real voter first, then an unsolved probe with the same identity: the probe gets the success page and is stored HELD (no "already voted" answer for an unsolved probe); one counted ballot |
| `test_invalidating_a_solved_squatter_frees_the_identity` (same 6 cases) | a solved ballot invalidated through the admin action frees its phone and email: the real voter is counted |
| `test_second_solved_ballot_with_the_same_phone_is_still_refused` | second solved ballot, same phone (other email) → VOTE-DUP, one ballot |
| `test_second_solved_ballot_with_the_same_email_in_other_case_is_still_refused` | same email in other case (other phone) → VOTE-DUP, one ballot |
| `test_a_solved_ballot_held_for_datacenter_still_blocks_the_identity` | a solved ballot HELD for a datacenter ASN is live: second solved ballot with the same phone, or the same email in other case, → `AlreadyVoted` |
| `test_eight_parallel_solved_ballots_for_one_identity_store_exactly_one` (concurrency; shared phone, shared email) | 8 threads, different networks, all solved → exactly one ballot stored, 7 `AlreadyVoted` |
| `test_recounting_an_invalidated_squatter_next_to_a_live_ballot_is_skipped_with_a_warning` | bulk "count" including an invalidated ballot whose phone a live solved ballot holds → HTTP 200, one warning with the ballot id and no phone or email, that ballot unchanged and without an audit row; the other selected ballots are counted with exactly one audit row each |
| `test_holding_an_invalidated_squatter_next_to_a_live_ballot_is_skipped_too` | the same for the "hold" action |
| `test_a_bulk_action_with_nothing_to_skip_shows_no_warning` | control: invalidating two ballots shows no warning, two audit rows |
| `test_counting_a_held_unsolved_ballot_is_refused_when_the_phone_is_already_counted` | held unsolved ballot, phone already on a counted ballot → refused with the warning, stays held, no audit row, one counted |
| `test_counting_an_unsolved_ballot_is_refused_when_the_email_is_counted_in_other_case` | same for the email in another letter case |
| `test_counting_an_invalidated_unsolved_ballot_checks_the_twin_too` | an invalidated unsolved ballot is refused the same way |
| `test_counting_a_held_unsolved_ballot_without_a_counted_twin_works` | control: a HELD twin, an invalidated twin and blank identities do not block; counted with one audit row each |
| `test_two_unsolved_twins_selected_together_count_only_the_first` | two unsolved ballots of one person selected together → the older is counted, the other stays held, one warning, one counted ballot |
| `test_already_counted_ballot_selected_again_is_not_refused` | control: counting a counted ballot again shows no warning |
| `test_a_solved_ballot_after_staff_counted_an_unsolved_one_is_held_for_staff` (same phone; same email in other case) | after staff count an unsolved ballot, the real voter's solved ballot is stored HELD with reason `identity_counted`, sees the success page, exactly one counted ballot remains; staff cannot count it next to the other |
| `test_a_counted_solved_twin_still_raises_already_voted_not_a_held_row` | control: against a counted solved ballot the second solved ballot is still VOTE-DUP and stores nothing |
| `test_a_clean_solved_ballot_with_no_counted_twin_is_counted` | control: an unsolved HELD twin (not counted by staff) does not hold the real voter's ballot |
| `test_has_counted_twin_ignores_the_ballot_itself_and_blanks` | the helper excludes the given ballot and never matches a blank phone or email |
| `test_the_twin_check_compares_email_like_the_constraint_not_like_iexact` | the check uses `Lower()` like the unique index, not `__iexact` (UPPER); locale-dependent, passes on a database without the case mapping |
| `test_identity_lock_keys_are_stable_and_case_blind_and_skip_blanks` | `lock_identity` takes one advisory lock per non-blank identifier (read from `pg_locks`), none for blanks; keys are signed 32-bit, pinned to fixed values (not Python `hash()`), and an email in another letter case takes the same lock (database `lower()`) |
| `test_staff_counting_while_the_real_voter_casts_leaves_one_counted_ballot` (concurrency) | the admin "count" of unsolved ballot X is paused before its commit; the real voter's solved ballot with the same phone is cast meanwhile → it waits, then is stored HELD `identity_counted`; exactly one counted ballot for the phone |
| `test_the_real_voter_casting_while_staff_count_leaves_one_counted_ballot` (concurrency) | the other order: the voter's ballot is classified counted and paused before commit; staff count X meanwhile → X is skipped with the warning, no audit row, one counted ballot |
| `test_a_ballot_erased_while_staff_wait_for_the_lock_is_left_alone` | `_bulk` re-reads the row after the lock; a ballot erased meanwhile is skipped, not counted on its old values |
| `test_holding_a_ballot_sets_staff_review_but_keeps_an_earlier_reason` | "hold" sets `held_reason=staff_review`; a ballot already held for `datacenter` keeps that reason |
| `test_leaving_invalidated_clears_the_invalidation_but_counting_keeps_held_reason` | counting or holding an invalidated ballot clears `invalidated_reason` and `invalidated_by`; counting keeps `held_reason`; one audit row per move |
| `test_invalidating_sets_the_reason_and_the_staff_member` | control: invalidating sets `invalidated_reason=staff_bulk` and `invalidated_by` |

### Voting: small back-end items (A6)

`voting/tests/test_vote_small_items.py`.

| Test | Assert |
|---|---|
| `test_a_bad_phone_with_valid_ticks_does_not_call_turnstile` | valid game, invalid phone → 400, `ERR_PHONE_INVALID` shown, `core.turnstile.verify` not called, no ballot |
| `test_control_a_valid_ballot_calls_turnstile_exactly_once` | a valid ballot calls it exactly once with the posted token and is counted |
| `test_the_setting_is_one_and_the_check_is_silent` | `CHOICES_PER_BALLOT == 1` and no `voting.E001` |
| `test_any_other_value_fails_the_system_check` (2, 0, 3, "1", None) | `override_settings` → exactly one Error `voting.E001` |
| `test_manage_py_check_refuses_to_pass_with_another_value` | `manage.py check` raises `SystemCheckError` with `CHOICES_PER_BALLOT=2`, passes with 1 |
| `test_the_check_is_registered_with_django` | the check function is in Django's registry (voting/apps.py `ready()` imports it) |
| `test_superuser_can_filter_ballots_by_team_answer_and_size` | the ballot list offers `has_team` (Unknown for pre-question ballots) and `team_size`; each filter returns exactly the matching ballots |
| `test_supervisor_is_not_offered_the_team_filters_and_cannot_use_them_in_the_url` | supervisor's ballot list shows no `has_team`/`team_size` (status filter still offered); those lookups typed into the URL answer 400 |
| `test_vote_report_counts_the_team_question_over_counted_ballots_only` | `vote_report` prints yes (per team size 2–5), no, unanswered over COUNTED ballots; held and invalidated ballots are not counted |
| `test_vote_report_with_no_ballots_prints_zero_team_lines` | zeros, no error |
| `test_vote_report_lists_held_ballots_by_reason` | "Held ballots by reason" lists each reason with its count |

## Registration (the seat race)

| Test | Assert |
|---|---|
| `test_seat_race_last_seat` (concurrency) | 15 confirmed exist; 2 players claim simultaneously → exactly 1 confirmed, 1 waitlisted at position 1; never 17 confirmed |
| `test_seat_cap_never_exceeded` (concurrency) | 10 threads claim 3 remaining seats → exactly 3 confirmed, rest waitlisted in FIFO order |
| `test_one_tournament_per_player` | player with active registration registers for another game → rejected with the Arabic message; concurrency variant: 2 simultaneous registrations for different games → exactly 1 active |
| `test_same_phone_is_same_player` | second registration with same normalized phone reuses the Player row (and then hits the one-tournament rule) |
| `test_waitlist_fifo_promotion` | 3 waitlisted (pos 1,2,3); confirmed player withdraws → pos 1 becomes confirmed, others shift to 1,2; AuditLog row written |
| `test_withdraw_idempotent` | double-POST withdraw → one state change, one promotion |
| `test_waitlist_cap` | waitlist full → rejection message, no row |
| `test_registration_phase_gate` | POST outside the registration window → 403, no row |
| `test_manage_token_unguessable` | token length/entropy ≥ 128 bits; wrong token → 404 (not 403; no oracle) |
| `test_registration_email_queues_manage_link` | registration with email → exactly one OutboxEmail row containing the manage URL; without email → no row; an SMTP failure later never affects the registration itself |

## Bracket

| Test | Assert |
|---|---|
| `test_result_advances_winner` | enter result in R16 slot 1 → winner appears as player1 of the correct QF match; match `done`; AuditLog with before/after |
| `test_winner_must_be_participant` | winner id not in {player1, player2} → ValidationError/CHECK violation |
| `test_result_correction_pending_downstream` | admin corrects a result while downstream match pending → downstream slot updated, audited |
| `test_result_correction_blocked_downstream_done` | downstream already `done` → correction refused, attempt logged |
| `test_referee_cannot_edit_siteconfig` | role/permission boundaries: referee can enter results, cannot touch SiteConfig/exports |
| `test_draw_seeds_16` | draw command on 16 confirmed → 8 R16 matches, every player exactly once, deterministic under a fixed seed |
| `test_draw_with_byes` | 14 confirmed → 2 byes as forfeit wins, bracket still resolves |
| `test_bracket_always_reaches_a_champion[2..16]` | every player count 2..16: results entered through `enter_result` for every playable match end with a champion after exactly n−1 results; void matches stay empty and pending (`bracket/tests/test_underfilled_draw.py`) |
| `test_staff_results_never_lists_an_unplayable_match[2..16]` | the referee list only ever contains matches with both players known |
| `test_draw_refuses_fewer_than_two_players[0,1]` | draw raises, creates nothing, writes no audit row |
| `test_correction_looks_past_byes_to_the_next_real_match` / `test_propagate_resolves_a_chain_of_byes_and_reports_it` | corrections skip bye matches; a chain of byes resolves recursively and is reported |

## Invitations / check-in

| Test | Assert |
|---|---|
| `test_checkin_single_use_concurrent` (concurrency) | 2 simultaneous scans of one token → exactly one succeeds; other gets "already checked in" with time + actor |
| `test_checkin_requires_sent_status` | `created`/`revoked`/`checked_in` tokens cannot check in |
| `test_invite_page_uniform_404` | unknown and revoked tokens → identical 404 |
| `test_invitation_creates_outbox_row` | creating + marking sent queues the email; SMTP failure leaves status `queued`/`failed` with retry scheduled; invitation unaffected |
| `test_outbox_skip_locked` | two workers tick simultaneously → each email sent once |

Player badges ride the same door (entry badges 2026-11-24; `registration/tests/test_checkin.py`,
`registration/tests/test_badge_page.py`, player rows in `invitations/tests/test_staff_checkin_page.py`):

| Test | Assert |
|---|---|
| `test_checkin_single_use_concurrent` (concurrency, player) | 2 simultaneous scans of one badge QR → exactly one OK, other "already" with time + actor |
| `test_checkin_requires_confirmed_registration` | waitlisted / withdrawn / removed / no registration / unknown token → INVALID at the door |
| `test_undo_checkin_rearms_token` | audited admin reversal clears the record and the same QR checks in again |
| `test_badge_qr_is_checkin_token_not_manage_token` | the badge page never contains the manage secret; its QR data is exactly `checkin_token` |
| `test_badge_404_cases` | wrong token, non-confirmed statuses, and pre/vote/permits phases → uniform 404 with identical bodies |
| `test_badge_print_css_suppresses_browser_headers` | the print stylesheet authors `@page` margins, so browsers drop their default header/footer (the page URL — on the player badge that would be the manage link) |
| `test_no_inline_event_handlers_in_templates` / `test_no_inline_script_blocks_in_templates` (`core/tests/test_no_inline_script.py`) | no template has an inline `on…=` handler or inline `<script>`: the production CSP has no `'unsafe-inline'`, so they never run (the badge print button was dead in production — review 2026-12-07); print buttons use `data-print`, wired in `static/js/main.js` |

Attendance badges (visitors + booth exhibitors, 2026-12-09;
`invitations/tests/test_attendance.py`):

| Test | Assert |
|---|---|
| `test_attend_creates_sent_invitation_and_queues_email` | valid POST creates a SENT invitation of the chosen kind and queues the confirmation email containing the badge URL |
| `test_attend_duplicate_phone_resends_email_only` | same kind+phone again → no new row, the STORED email gets the link again, and the response never contains the badge URL (no credential oracle) |
| `test_attend_duplicate_phone_race` (concurrency) | 2 simultaneous posts with one phone → exactly one row (uniq_active_attendee_phone) |
| `test_attend_booth_requires_org` | booth kind without an org name → form error ATTEND-ERR-ORG, nothing created |
| `test_attend_closed_before_registration` / `test_attend_closed_after_archive` | pre/vote/permits → closed page; POST → 403; archive → closed |
| `test_attend_requires_privacy_notice` | unfilled privacy placeholders → closed page, no data collected |
| `test_attend_turnstile_rejected` | failed/unreachable Turnstile → 400 ERR-RETRY, nothing created |
| `test_visitor_booth_badge_labels` | the badge page shows the right Arabic kind label per kind and the booth badge carries the org name |
| `test_visitor_checkin_at_door` | a self-registered badge QR checks in once at /staff/checkin/; second scan → "already" |
| `test_vip_print_list_excludes_attendees` | /staff/print/vips/ lists kind=vip only |
| `test_attend_network_flood_limited` | over ATTEND_PER_NETWORK_10MIN verified POSTs from one network → 429, nothing created (invitations/abuse.py) |
| `test_attend_junk_posts_do_not_use_up_the_network_budget` | invalid forms and failed Turnstile posts do not count, so one person on the venue NAT cannot lock others out |
| `test_attend_duplicate_without_stored_email_gives_the_same_neutral_message` | dup against a row with no stored email → nothing sent, the same neutral ATTEND-DUP (no "has an email" oracle) |
| `test_attend_new_phones_cannot_bomb_one_inbox` | one address typed with new phones → badges created and shown on screen, but at most ATTEND_EMAILS_PER_ADDRESS emails per 15 min (case-insensitive) |
| `test_attend_active_badges_per_address_are_capped` | over ATTEND_PER_EMAIL active self-registered badges on one address → 429 ATTEND-EMAIL-LIMIT; revoked and VIP rows do not count |
| `test_attend_email_cap_race` (concurrency) | 5 parallel posts, one address, cap 2 → exactly 2 rows (advisory lock per address) |
| `test_attendee_invite_page_is_an_entry_pass_not_a_vip_invitation` | /invite/<token>/ for visitor/booth shows ENTRY PASS and the kind label, never the VIP wording |
| `test_vip_invite_page_is_unchanged` | VIP invitation page keeps its gold VIP card |
| `test_attend_success_page_shows_no_template_comments` | no template comment text leaks onto the public success page |
| `test_attend_overlong_email_is_a_form_error_not_a_500` | 254+-char valid-format email → the ARABIC max-length form error (not Django's English), never a DataError |
| `test_staff_can_record_multiple_visitors_without_phones` | empty phones are exempt from uniq_active_attendee_phone |
| `test_attend_rejects_non_public_kind_in_arabic` | tampered kind=vip → Arabic form error, nothing created (vip stays staff-only; team audit 2026-12-09) |
| `test_attend_revoked_badge_frees_the_phone` | a REVOKED row's phone can register again → fresh SENT badge (pins ~Q(status='revoked') in the constraint) |
| `test_attend_duplicate_recovery_skips_revoked_rows` | revoked + active row on one phone → the repeat emails the ACTIVE row's address, never a dead badge link |
| `test_attend_claiming_staff_created_row_promotes_it_to_sent` | dup against a staff row still in CREATED → promoted to SENT before emailing, so the QR works at the door |
| `test_attend_phone_probing_limited` | over ATTEND_PHONE_ATTEMPTS_PER_DAY POSTs naming one phone → generic 429, the same page whether or not the number is registered (one number cannot be replayed all day) |
| `test_attend_daily_network_creation_ceiling` | over ATTEND_CREATED_PER_NETWORK_DAY verified POSTs from one network → 429, nothing created |
| `test_attend_resend_window_is_per_badge_not_per_inbox` | two badges on one inbox: a fresh email about one does not swallow the other's resend; moves only one badge's clock, so the old per-address rule fails it |
| `test_attend_overlong_organization_shows_one_error` | booth with an over-long name → the length error only, not also "enter the name" (QA 2026-12-15) |
| `test_attend_staff_row_without_email_is_not_promoted` | dup against a CREATED staff row with no address → stays CREATED, nothing emailed, no audit row (security review 2026-12-15) |
| `test_attend_email_cap_holds_across_domain_spellings` | upper-case, full-width and soft-hyphen spellings of one domain are stored as one address and share one email budget (security review 2026-12-15) |
| `test_attend_email_bombing_capped_per_address` | over ATTEND_EMAILS_PER_ADDRESS_DAY creations naming one inbox → row created and badge link shown, email skipped, no false "emailed" claim |
| `test_purge_pii_scrubs_active_attendees` | purge_pii blanks all attendee phones in one UPDATE without tripping the constraint |

## Printed event-day fallback (print kit 2026-12-07)

`core/tests/test_print_kit.py` — `/staff/print/bracket/`, `/staff/print/players/`,
`/staff/print/vips/` (docs/plan.md "Never cut: the printed event-day fallback"):

| Test | Assert |
|---|---|
| permissions | anonymous and door → 403 on all three; referee → bracket only; the two lists stay superuser-only even for a staff user holding `view_player` / `view_invitation`; verified TOTP device required (REQUIRE_2FA) |
| `test_bracket_sheet_is_not_phase_gated` | in PRE the public bracket hides the tags, the print sheet shows them |
| `test_one_sheet_per_game_with_the_public_match_numbers` | one `.print-sheet` per confirmed game; 15 matches numbered م1–م15; a game without a draw says so |
| `test_results_in_are_printed_and_open_slots_are_blank_lines` | score and winner mark on a played match; the winner already in the next round; "فائز م2" on the open slot |
| `test_bracket_sheet_shows_gamer_tags_only` | no full names or phones on the bracket sheet; no audit row |
| `test_every_view_of_the_player_list_is_audit_logged` / `..._vip_list_...` | one AuditLog row per view (actor, model, count) |
| `test_vip_list_shows_only_valid_guests_and_no_contact_details` | SENT/CHECKED_IN only; no email or phone on the door sheet |
| `test_print_pages_are_never_cached` | `Cache-Control: no-store` on all three |
| `test_print_css_uses_a4_without_browser_headers_and_a_page_per_game` | named `@page` rules (A4 landscape for brackets, A4 portrait for lists) with `margin: 0`; page break after each sheet |

## Phases & misc

| Test | Assert |
|---|---|
| `test_phase_derivation` | `current_phase()` for datetimes around each boundary (incl. exactly-at-boundary) in Asia/Riyadh |
| `test_scheduler_not_authoritative` | with scheduler never fired, forms still close at the configured time |
| `test_cached_pages_set_no_cookies` | GET `/`, `/bracket/...` responses: correct Cache-Control, **no Set-Cookie, no CSRF token in body** |
| `test_bypass_pages_no_store` | `/vote/`, `/register/...`, `/r/...`: `Cache-Control: no-store` |
| `test_export_audit_logged` | admin CSV export writes an AuditLog row |
| `test_pii_purge_command` | end-of-life command removes PII per the retention spec in data-model.md, keeps results/audit |

## Audit 2026-11-13 additions

| Test file | Covers |
|---|---|
| `registration/tests/test_abuse.py` | Turnstile on registration (fail and outage both reject); per-client/device/network/phone limits keyed on the trusted client IP; hashes only; bulk removal promotes only real waitlisted players in FIFO order; phone release; operator actions admin-only |
| `invitations/tests/test_roles.py` | door = check-in permission only, no admin, no VIP contacts; referee boundaries; invitation status only via audited services; staff pages need a verified TOTP device. 2026-12-15: the "misconfigured group" test now means write-closed (view shows names only, never contact details; no add/change/action) because the supervisor role needs `view_invitation` |
| `core/tests/test_production_settings.py` | production refuses to start without CF_ORIGIN_TOKEN / Turnstile / SITE_BASE_URL (subprocess); CSP middleware |
| `core/tests/test_privacy_gate.py` | registration closed while the privacy notice has [placeholders]; SiteConfig admin refuses; `check_privacy` |
| `core/tests/test_audit_misc.py`, `voting/tests/test_audit_fixes.py` | manage-link regeneration, outbox bodies, CSV formula injection, purge safety, draw seed, deploy/CI/Docker hygiene, unicode digits, ballot admin read-only, 14-day signals strip |

Tests run with the privacy gate switched off (conftest.py) unless marked
`@pytest.mark.real_privacy_notice`, because the real notice still has placeholders.

## Supervisor role (2026-12-15)

`core/tests/test_supervisor_role.py` (+ one rewritten test in `invitations/tests/test_roles.py`).
Seeded with a real-looking phone, email, check-in token, manage hash, three invitation
tokens (VIP, visitor, booth), ballot hashes/ASN/signals and an audit reason; every
assertion is on those values in the HTML. Each "must not" was first shown red with only the
group added (ballot actions ran for a view-only user; `?phone__startswith=` worked as a URL
filter).

| Test | Assert |
|---|---|
| `test_supervisor_group_holds_exactly_the_view_permissions` | the group is exactly the eight `view_*` permissions, nothing else |
| `test_setup_roles_is_idempotent_and_leaves_referee_and_door_alone` | run three times: one group, same permissions; referee = view+change match, door = check-in only |
| `test_rerunning_setup_roles_takes_back_a_permission_added_by_hand` | a stray `change_player` on the group is removed by the next run |
| `test_supervisor_can_open_every_list_and_detail_page` | 200 on list, detail, history and search/filter variants of game, player, registration, ballot, invitation (all kinds), match, audit log |
| `test_no_secret_value_appears_on_any_page_a_supervisor_can_open` | none of the seeded secrets (phone, email, tokens, `/invite/` links, hashes, ASN, signals, audit reason, draw seed) in any of those pages |
| `test_control_the_admin_does_see_those_values` | the same pages do show them to an admin (keeps the test above honest) |
| `test_supervisor_sees_names_tags_organisation_game_status_and_counts` | what a supervisor does see; the ballot list has the chosen-game filter |
| `test_supervisor_is_refused_everything_else` | SiteConfig, Outbox, TierStat, users, groups, TOTP devices, every add page, `/staff/print/players/`, `/staff/print/vips/`, `/staff/results/`, `/staff/checkin/` → 403 |
| `test_supervisor_cannot_delete_anything` / `..._change_anything_through_the_change_forms` | 403 on delete and on POST to change forms; data and audit log unchanged |
| `test_game_list_is_not_editable_in_place_for_a_supervisor` | `list_editable` formset POST changes nothing |
| `test_every_admin_action_and_export_is_refused_for_a_supervisor[...]` | all 16 action names (CSV exports, hold/count/invalidate, remove, release phone, regenerate link, mark sent, revoke, undo check-in, retry, delete_selected): no CSV served, database and audit log unchanged |
| `test_the_action_menu_is_empty_for_a_supervisor_and_full_for_an_admin` / `test_admin_actions_still_work_for_an_admin` | admins keep every action and export (audit row written) |
| `test_outbox_and_siteconfig_stay_closed_even_if_a_group_is_misconfigured` / `test_outbox_and_siteconfig_still_open_for_an_admin` | a staff user mistakenly granted core permissions still gets 403 on the email outbox and SiteConfig and does not see them on the index; an admin still opens both (security review 2026-12-15, L4) |
| `test_searching_a_secret_gives_no_match_signal_to_a_supervisor[...]` | search by phone, email, token, IP hash, ASN, audit text returns the same rows as searching for nonsense; admin control finds them |
| `test_a_secret_field_cannot_be_used_as_a_url_filter_by_a_supervisor[...]` | `?phone__startswith=`, `?contact_email__icontains=`, `?token__startswith=`, `?player__phone__...`, `?ip_hash=...`, `?after__icontains=` → 400; admin control still matches |
| `test_every_model_field_a_supervisor_may_not_see_is_refused_as_a_filter` | every concrete model field outside `supervisor_fields`, on every admin using the mixin, answers 400 (a new model field stays hidden until listed) |
| `test_a_staff_user_with_extra_change_permission_still_cannot_use_the_invitation_admin` | add/change on Invitation stay superuser-only even if a user is given the permissions |
| `test_the_supervisor_goes_through_the_same_totp_site_as_everyone` | OTPAdminSite refuses an unverified supervisor session |
| `test_referee_and_door_are_exactly_as_before` / `test_the_supervisor_cannot_use_result_entry_or_checkin_actions` | referee and door keep their pages and lose nothing; supervisor POSTs to results and check-in are 403 and change nothing |

## QA audit 2026-12-07 additions

| Test file | Covers |
|---|---|
| `core/tests/test_qa_2026_12_07.py` | Arabic (never Django-English) registration form errors: required, email, max length, null byte, consent; anonymous `/staff/results/` and `/staff/checkin/` redirect to `/staff/login/?next=` while a signed-in user without permission still gets 403; a phase-gated POST outside its window returns the themed Arabic closed page with 403 + no-store (vote before/after, registration, unfinished privacy notice); `{% fill %}` puts values at the placeholder with escaping (vote form, results note, manage page, staff bar); the manage-link email carries an Arabic status |

## Browser dress rehearsal 2026-12-07 fixes

| Test file | Covers |
|---|---|
| `core/tests/test_rehearsal_2026_12_07.py` | badge name has its own dark colour (not the global white h1); CSRF failure renders the Arabic themed 403 (no-store, link back to the form) on register, vote and staff pages; permission denial says "no permission" and links to `/staff/` (staff paths) or home; home CTAs follow the phase (EVENT/ARCHIVE point to the bracket, no `#join` panel or "REGISTER NOW" rail); wrong number of vote ticks names the count and keeps the ticks; Turnstile widget only when enabled (vote); phone error is phone-specific, sits under the phone input, and the input has `type=tel`/`inputmode`/`dir`/`autocomplete`; byes are labelled «تأهّل مباشر» (public + print + live-script label) while a real forfeit keeps «انسحاب»; waitlisted manage page has a clock icon, confirmed keeps the tick; manage-link copy button ships `hidden` and is wired from `main.js` |

## Security gate 2026-12-15

| Test file | Covers |
|---|---|
| `invitations/tests/test_security_2026_12_15.py` | malformed `/invite/<token>/`, `/badge/` and `/r/<token>/…` (NUL byte, spaces, 65 characters) give the same 404 as an unknown token; door lookup and both confirm kinds with a NUL or 5,000-character token, and a NUL in `?q=`, answer CHECKIN-INVALID instead of a 500; real tokens and the search still work; player manage tokens are hashed before the lookup (no bug there) |
| `voting/tests/test_security_2026_12_15.py` | a 5,000-digit `choices` value is a normal bad ballot (400, not a 500); wrong number of ticks does not call Turnstile (docs/voting.md order) while a valid ballot still does; no cookie + bad ticks still sets one; the unsolved-ballot ceiling stores nothing above `VOTE_UNSOLVED_PER_NETWORK_HOUR` per network per hour, shows the same page, leaves other networks and solved ballots alone, forgets ballots older than an hour, stores only the network hash |
| `bracket/tests/test_security_2026_12_15.py` | malformed `match_id` re-shows the page with STAFF-ERR-SAVE, an unknown well-formed one is a 404; a hand-made POST cannot finish a match with one player; a feeder's result cannot overwrite a match that is already decided (whole transaction rolls back); normal play-through still advances |
| `core/tests/test_production_settings.py` (extended) | `build-only`, `dev-only-*`, empty, 1-character, blank and under-32-character `SECRET_KEY` / `SIGNALS_SALT` / `INTERNAL_TOKEN` / `CF_ORIGIN_TOKEN` stop startup; Turnstile placeholders too; `SITE_BASE_URL` with a path, query, fragment, userinfo, localhost, private/loopback IP or a dotless host stops startup; the Dockerfile's collectstatic values satisfy those checks and are not `build-only`; an unhandled exception under production settings logs an ERROR with traceback to stderr while ADMINS stays empty and no form data appears; `Permissions-Policy` allows only the door camera and the scanner uses nothing else; `LOGIN_REDIRECT_URL` is the staff home; `gha-creds-*.json` is in `.dockerignore` and `.gitignore` |

## Privacy review 2026-12-15

All of these fail on `main` and pass on `feat/privacy-erasure`.

| Test | Assert |
|---|---|
| `voting/tests/test_notice_gate.py::test_vote_get_is_a_closed_page_without_form_or_cookie` | notice incomplete, vote window → closed page (PHASE-SOON), no form, no CSRF token, no voter cookie |
| `voting/tests/test_notice_gate.py::test_vote_post_is_refused_and_stores_nothing` | notice incomplete → POST 403 + closed page, no ballot, no cookie |
| `voting/tests/test_notice_gate.py::test_home_has_no_vote_links_while_the_gate_keeps_the_vote_closed` | no `/vote/` link on the home page while the vote is gated (`vote_open`) |
| `voting/tests/test_notice_gate.py::test_results_pages_do_not_depend_on_the_notice` | `/vote/results/` and the post-close `/vote/` totals stay as they were |
| `core/tests/test_erase_person.py` (39 tests) | `erase_person`: report-only without `--yes`, output free of personal data, exactly one selector, phone normalised like the forms; player anonymised and nobody else touched; old manage link and badge token dead; phone free and not inherited; seat released before the draw; after the draw the bracket, JSON and print sheet still render with `player-<id>` and a played match keeps its winner; invitations with the same phone scrubbed, tokens dead, checked-in keeps status; outbox deleted, shared address keeps the other person's queued mail; attempts deleted; typed reasons blanked for them only; admin history; exactly one personal-data-free audit row; idempotent; every phase; **the vote (2026-12-16 review, A3):** the ballot is erased by `--phone` in another spelling, by `--email` in other case with an upper-case or full-width domain, and by the player's or invitation's phone; a person known only from a ballot is erased, a second run finds nothing and logs nothing; `--email` and `--phone` each match their own field only, `--email` does not touch players; an invalid `--email` is a `CommandError`; name, phone and email blanked while status, choices, team answer, hashes, ASN, signals, reasons and `created_at` stay field by field; `tally()` identical before and after; another person's ballot untouched; report-only changes nothing; report and the `person.erase` audit row carry the ballot count and ids and no phone, email or name; the email rule is the vote form's (`voting.forms.normalize_email`); email compared with `Lower()`, not `__iexact` |
| `core/tests/test_retention_review.py::test_purge_blanks_typed_reasons_but_keeps_the_audit_rows` | `purge_pii` blanks `reason` in audit rows, keeps the rows, actor, action, object id |
| `core/tests/test_retention_review.py::test_a_failed_email_loses_its_body_at_the_final_failure` | a mail that reaches `failed` keeps recipient and subject, loses its body |
| `core/tests/test_retention_review.py::test_a_retried_row_with_a_cleared_body_is_not_sent_empty` | the admin "retry" on a cleared row fails again instead of sending an empty mail |
| `core/tests/test_retention_review.py::test_a_purged_player_gets_a_new_badge_token_too` | `purge_pii` replaces `Player.checkin_token` |
| `core/tests/test_retention_review.py::test_the_purge_leaves_no_failed_mail_at_all`, `::test_purge_strips_signals_but_keeps_status_and_hashes` | pins (they pass on `main` too): failed mail does not survive the purge; ballot status and hashes stay, signals go |
| `invitations/tests/test_consent_at.py` | `Invitation.consent_at` set on self-service creation, NULL for staff rows, unchanged by a repeat, never rendered, `editable=False` |
| `core/tests/test_privacy_notice_content.py` | the attendance paragraphs are in the notice, add no `[placeholder]`, and match `docs/content-ar.md` row for row |

## CI (GitHub Actions)

- Job 1: ruff check + format check.
- Job 2: pytest with a `postgres:16` service container; run full suite including concurrency
  marks. Fail the build on any failure.
- Job 3 (later): `npm run build` + budget check (bundle gzip size ≤ 250 KB, fail if over).
- Runs on every push/PR to `main`. Deploy workflow (operations.md) requires green CI.

### Staff login page (QA 2026-12-15)

| Test | Pins |
|---|---|
| `test_staff_login_page_has_the_code_field_before_any_password_is_typed` | with 2FA on, GET `/staff/login/` shows username, password and the code field (no device list, no challenge button) — the page the URLconf really installs, not a posted form |
| `test_staff_can_sign_in_using_only_the_fields_the_page_shows` | filling only the inputs present on the page signs a staff user in |
| `test_staff_login_page_has_no_code_field_when_2fa_is_off` | local runs without 2FA show no code field |

