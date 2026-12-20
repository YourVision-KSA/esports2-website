"""Erasing ONE person (`manage.py erase_person`, privacy review 2026-12-15, finding 3).

The notice (S8) promises deletion on request, but admin delete is refused, withdraw +
release_phone keeps name and email, and after the draw a Player cannot be deleted at all
(Match -> Registration is PROTECT). erase_person anonymises one person the way purge_pii
anonymises everyone, in every phase, and leaves the bracket working."""

import json
from io import StringIO

import pytest
from django.contrib.admin.models import CHANGE, LogEntry
from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType
from django.core.management import CommandError, call_command

from bracket import services as bracket_services
from bracket.draw import draw
from bracket.models import Match
from conftest import make_player, set_phase
from core import audit
from core.models import AuditLog, OutboxEmail
from core.phases import Phase
from invitations import services as invitation_services
from invitations.models import Invitation
from registration import abuse, services
from registration.models import Player, Registration, RegistrationAttempt
from voting import services as vote_services
from voting.models import Ballot, BallotChoice

pytestmark = pytest.mark.django_db

PHONE = "0551234567"
NORMALIZED = "+966551234567"
NAME = "سارة العتيبي"
EMAIL = "sara.otaibi@example.com"
TAG = "SaraTag77"


def erase(*args, expect_error=False):
    out = StringIO()
    call_command("erase_person", *args, stdout=out, stderr=out)
    return out.getvalue()


def register_sara(game, *, phone=PHONE, email=EMAIL, tag=TAG, name=NAME):
    registration, raw = services.register(
        full_name=name, phone=phone, email=email, game=game, game_player_id=tag
    )
    return registration, raw


def everything_in_the_database():
    """All text of every personal-data row, to prove a string is gone."""
    chunks = []
    for model in (Player, Registration, Invitation, OutboxEmail, RegistrationAttempt, AuditLog):
        for row in model.objects.all().values():
            chunks.append(json.dumps(row, default=str, ensure_ascii=False))
    for entry in LogEntry.objects.all().values("object_repr", "change_message"):
        chunks.append(json.dumps(entry, ensure_ascii=False))
    return "\n".join(chunks)


# ------------------------------------------------------------------ selectors and safety


def test_without_yes_it_only_reports(game):
    register_sara(game)
    out = erase("--phone", PHONE)
    assert "--yes" in out
    player = Player.objects.get()
    assert player.full_name == NAME and player.email == EMAIL
    assert not AuditLog.objects.filter(action="person.erase").exists()


def test_the_report_names_no_personal_data(game):
    register_sara(game)
    out = erase("--phone", PHONE)
    for secret in (NAME, EMAIL, TAG, NORMALIZED, PHONE):
        assert secret not in out  # the output lands in Cloud Run job logs


def test_exactly_one_selector_is_required(game):
    register_sara(game)
    with pytest.raises(CommandError, match="exactly one of --phone, --email, --player-id"):
        erase("--yes")
    with pytest.raises(CommandError, match="exactly one of"):
        erase("--phone", PHONE, "--player-id", "1", "--yes")
    with pytest.raises(CommandError, match="exactly one of"):
        erase("--phone", PHONE, "--email", EMAIL, "--yes")


def test_an_invalid_phone_or_unknown_person_is_an_error(game):
    with pytest.raises(CommandError):
        erase("--phone", "12345", "--yes")
    with pytest.raises(CommandError, match="nothing"):
        erase("--phone", "0509999999", "--yes")
    with pytest.raises(CommandError, match="nothing"):
        erase("--player-id", "99999", "--yes")
    with pytest.raises(CommandError, match="nothing"):
        erase("--invitation-id", "99999", "--yes")


def test_phone_is_normalised_like_the_forms_do(game):
    register_sara(game)
    erase("--phone", "٠٥٥١٢٣٤٥٦٧", "--yes")  # Arabic-Indic digits, the same number
    assert Player.objects.get().full_name != NAME


# ------------------------------------------------------------------ before the draw


def test_player_is_anonymised_and_nobody_else_is_touched(game):
    set_phase(Phase.REGISTRATION)
    registration, raw = register_sara(game)
    other = make_player(5, full_name="Other Person", email="other@example.com")
    old_checkin = registration.player.checkin_token

    out = erase("--phone", PHONE, "--yes")

    player = Player.objects.get(pk=registration.player_id)
    assert player.full_name == f"player-{player.pk}"
    assert player.phone == f"purged-{player.pk}"
    assert player.email == ""
    assert player.manage_token_hash == f"purged-{player.pk}"
    assert player.checkin_token != old_checkin
    other.refresh_from_db()
    assert other.full_name == "Other Person" and other.email == "other@example.com"
    assert "Erased" in out


def test_old_manage_link_and_badge_token_stop_working(client, game):
    set_phase(Phase.REGISTRATION)
    registration, raw = register_sara(game)
    old_checkin = registration.player.checkin_token
    assert client.get(f"/r/{raw}/").status_code == 200

    erase("--phone", PHONE, "--yes")

    assert client.get(f"/r/{raw}/").status_code == 404
    assert client.get(f"/r/{raw}/badge/").status_code == 404
    from invitations.services import CheckInResult

    result, _ = services.check_in(old_checkin, actor=None)
    assert result == CheckInResult.INVALID


def test_the_phone_is_free_and_the_new_owner_inherits_nothing(game):
    set_phase(Phase.REGISTRATION)
    registration, raw = register_sara(game)
    erase("--phone", PHONE, "--yes")

    new_reg, new_raw = services.register(
        full_name="Someone Else",
        phone=PHONE,
        email="new@example.com",
        game=game,
        game_player_id="NewTag",
    )
    assert new_reg.player_id != registration.player_id  # a fresh identity, not the old row
    assert new_raw and new_raw != raw
    assert Registration.objects.get(pk=registration.pk).game_player_id != "NewTag"


def test_before_the_draw_the_seat_is_freed_and_the_waitlist_moves_up(game):
    set_phase(Phase.REGISTRATION)
    game.seats = 2
    game.save()
    sara, _ = register_sara(game)
    fill_one = services.register(
        full_name="B", phone="0550000002", email="", game=game, game_player_id="b"
    )[0]
    waiting = services.register(
        full_name="C", phone="0550000003", email="", game=game, game_player_id="c"
    )[0]
    assert waiting.status == Registration.Status.WAITLISTED

    erase("--phone", PHONE, "--yes")

    sara.refresh_from_db()
    waiting.refresh_from_db()
    fill_one.refresh_from_db()
    assert sara.status == Registration.Status.WITHDRAWN
    assert sara.game_player_id == f"player-{sara.player_id}"
    assert waiting.status == Registration.Status.CONFIRMED
    assert fill_one.status == Registration.Status.CONFIRMED


# ------------------------------------------------------------------ after the draw


@pytest.fixture
def drawn(game):
    set_phase(Phase.EVENT)
    sara, _ = register_sara(game)
    for i in range(15):
        make_reg = services.register
        make_reg(
            full_name=f"P{i}",
            phone=f"+96650000{i:04d}",
            email="",
            game=game,
            game_player_id=f"tag{i}",
        )
    draw(game, seed=3)
    return game, sara


def test_after_the_draw_the_bracket_keeps_working_with_a_neutral_name(client, drawn):
    game, sara = drawn
    match = Match.objects.filter(game=game, round=1).filter(player1=sara).first() or (
        Match.objects.get(game=game, round=1, player2=sara)
    )
    referee = User.objects.create_user("ref", password="x", is_staff=True)
    bracket_services.enter_result(match, sara, "3-1", referee)  # a PLAYED match
    n_matches = Match.objects.count()

    out = erase("--phone", PHONE, "--yes")

    assert "bracket" in out  # tells the operator the slot stays
    assert Match.objects.count() == n_matches
    match.refresh_from_db()
    assert match.winner_id == sara.pk and match.status == Match.Status.DONE
    sara.refresh_from_db()
    assert sara.status == Registration.Status.CONFIRMED  # a referee decides about the slot
    neutral = f"player-{sara.player_id}"
    assert sara.game_player_id == neutral

    page = client.get(f"/bracket/{game.slug}/")
    assert page.status_code == 200
    body = page.content.decode()
    assert neutral in body and TAG not in body
    api = client.get(f"/api/bracket/{game.slug}.json")
    assert api.status_code == 200 and TAG not in api.content.decode()
    assert TAG not in everything_in_the_database()


def test_the_print_sheet_and_player_list_still_render(client, drawn):
    game, sara = drawn
    erase("--phone", PHONE, "--yes")
    client.force_login(User.objects.create_superuser("root", password="x"))
    assert client.get("/staff/print/bracket/").status_code == 200


# ------------------------------------------------------------------ the rest of the person


def make_invitation(**kw):
    defaults = dict(
        kind=Invitation.Kind.VISITOR,
        guest_name=NAME,
        organization="شركة الاختبار",
        contact_email=EMAIL,
        contact_phone=NORMALIZED,
        status=Invitation.Status.SENT,
    )
    defaults.update(kw)
    return Invitation.objects.create(**defaults)


def test_invitations_with_the_same_phone_are_scrubbed_and_their_tokens_die(client, game):
    visitor = make_invitation()
    vip = make_invitation(kind=Invitation.Kind.VIP, contact_phone="055 123 4567")  # as typed
    stranger = make_invitation(guest_name="Stranger", contact_phone="+966500000009")
    old_tokens = (visitor.token, vip.token)
    assert client.get(f"/invite/{visitor.token}/").status_code == 200

    out = erase("--phone", PHONE, "--yes")

    visitor.refresh_from_db()
    vip.refresh_from_db()
    stranger.refresh_from_db()
    for inv in (visitor, vip):
        assert inv.guest_name == "purged"
        assert inv.organization == "" and inv.contact_email == "" and inv.contact_phone == ""
        assert inv.status == Invitation.Status.REVOKED
        assert inv.token not in old_tokens
    assert stranger.guest_name == "Stranger" and stranger.status == Invitation.Status.SENT
    for token in old_tokens:
        assert client.get(f"/invite/{token}/").status_code == 404
        assert client.get(f"/invite/{token}/badge/").status_code == 404
    assert "2 invitation" in out


def test_a_checked_in_attendee_keeps_the_attendance_count(game):
    inv = make_invitation(status=Invitation.Status.SENT)
    invitation_services.check_in(inv.token, None)
    inv.refresh_from_db()
    assert inv.status == Invitation.Status.CHECKED_IN
    old_token = inv.token

    erase("--invitation-id", str(inv.pk), "--yes")

    inv.refresh_from_db()
    assert inv.status == Invitation.Status.CHECKED_IN and inv.checked_in_at is not None
    assert inv.guest_name == "purged" and inv.token != old_token


def test_invitation_selector_also_finds_the_player_with_that_phone(game):
    set_phase(Phase.REGISTRATION)
    registration, _ = register_sara(game)
    inv = make_invitation()
    erase("--invitation-id", str(inv.pk), "--yes")
    assert Player.objects.get(pk=registration.player_id).full_name != NAME


def test_player_id_selector_finds_the_invitations_with_that_phone(game):
    set_phase(Phase.REGISTRATION)
    registration, _ = register_sara(game)
    inv = make_invitation()
    erase("--player-id", str(registration.player_id), "--yes")
    inv.refresh_from_db()
    assert inv.guest_name == "purged"


def test_an_invitation_without_a_phone_is_erased_alone(game):
    inv = make_invitation(contact_phone="")
    other = make_invitation(guest_name="Other", contact_phone="")
    erase("--invitation-id", str(inv.pk), "--yes")
    inv.refresh_from_db()
    other.refresh_from_db()
    assert inv.guest_name == "purged" and other.guest_name == "Other"


def test_outbox_rows_to_the_persons_addresses_are_deleted(game):
    set_phase(Phase.REGISTRATION)
    registration, _ = register_sara(game)  # queues the manage-link email
    OutboxEmail.objects.create(
        to_email=EMAIL.upper(), subject="s", body_text="", status=OutboxEmail.Status.SENT
    )
    OutboxEmail.objects.create(
        to_email=EMAIL, subject="s", body_text=NAME, status=OutboxEmail.Status.FAILED
    )
    keep = OutboxEmail.objects.create(to_email="other@example.com", subject="s", body_text="x")
    assert OutboxEmail.objects.filter(to_email__iexact=EMAIL).count() == 3

    out = erase("--phone", PHONE, "--yes")

    assert list(OutboxEmail.objects.values_list("pk", flat=True)) == [keep.pk]
    assert "3 outbox" in out


def test_a_shared_address_keeps_the_other_persons_queued_mail(game):
    """A family inbox: the other badge's queued email must still be delivered."""
    set_phase(Phase.REGISTRATION)
    mine = make_invitation(contact_email="family@example.com")
    theirs = make_invitation(
        guest_name="Sibling", contact_phone="+966500000010", contact_email="family@example.com"
    )
    invitation_services.queue_badge_email(theirs)
    invitation_services.queue_badge_email(mine)
    assert OutboxEmail.objects.count() == 2

    out = erase("--invitation-id", str(mine.pk), "--yes")

    remaining = OutboxEmail.objects.get()
    assert theirs.token in remaining.body_text  # only the sibling's mail is left
    assert mine.token not in remaining.body_text
    assert "shared" in out


def test_registration_attempts_of_the_person_are_deleted(game):
    set_phase(Phase.REGISTRATION)
    registration, _ = register_sara(game)
    mine = RegistrationAttempt.objects.create(
        ip_hash="i", ua_hash="u", phone_hash=abuse.phone_hash(NORMALIZED), game=game,
        outcome="invalid",
    )  # fmt: skip
    linked = RegistrationAttempt.objects.create(
        ip_hash="i", ua_hash="u", game=game, outcome="registered", registration=registration
    )
    other = RegistrationAttempt.objects.create(
        ip_hash="i", ua_hash="u", phone_hash=abuse.phone_hash("+966500000001"), game=game,
        outcome="invalid",
    )  # fmt: skip
    erase("--phone", PHONE, "--yes")
    assert list(RegistrationAttempt.objects.values_list("pk", flat=True)) == [other.pk]
    assert not RegistrationAttempt.objects.filter(pk__in=[mine.pk, linked.pk]).exists()


def test_free_text_reasons_on_the_persons_audit_rows_are_blanked(game):
    set_phase(Phase.REGISTRATION)
    registration, _ = register_sara(game)
    staff = User.objects.create_user("staff", password="x", is_staff=True)
    services.release_phone(registration.player, staff, "Sara Otaibi asked, 0551234567")
    unrelated = make_player(9)
    audit.record(staff, "player.release_phone", unrelated, after={"reason": "keep this reason"})

    erase("--player-id", str(registration.player_id), "--yes")  # the phone was released

    assert "Sara Otaibi" not in everything_in_the_database()
    row = AuditLog.objects.get(action="player.release_phone", object_id=str(registration.player_id))
    assert row.after["reason"] == ""
    assert AuditLog.objects.get(object_id=str(unrelated.pk)).after["reason"] == "keep this reason"


def test_admin_history_of_the_persons_rows_is_anonymised_only_for_them(game):
    set_phase(Phase.REGISTRATION)
    registration, _ = register_sara(game)
    inv = make_invitation()
    stranger = make_invitation(guest_name="Stranger", contact_phone="+966500000009")
    staff = User.objects.create_user("staff", password="x", is_staff=True)
    for obj in (registration, inv, stranger):
        LogEntry.objects.create(
            user=staff,
            content_type=ContentType.objects.get_for_model(obj),
            object_id=str(obj.pk),
            object_repr=str(obj),
            action_flag=CHANGE,
            change_message="[{'changed': {'fields': ['guest_name']}}]",
        )
    erase("--phone", PHONE, "--yes")
    assert not LogEntry.objects.filter(object_repr__contains=NAME).exists()
    assert not LogEntry.objects.filter(object_repr__contains=TAG).exists()
    assert LogEntry.objects.get(object_repr__contains="Stranger")


def test_exactly_one_audit_row_with_no_personal_data(game):
    set_phase(Phase.REGISTRATION)
    register_sara(game)
    make_invitation()
    before = AuditLog.objects.count()

    erase("--phone", PHONE, "--yes")

    rows = AuditLog.objects.filter(action="person.erase")
    assert rows.count() == 1
    row = rows.get()
    assert row.actor is None
    text = json.dumps([row.object_id, row.model, row.before, row.after], ensure_ascii=False)
    for secret in (NAME, EMAIL, TAG, NORMALIZED, PHONE, "5512"):
        assert secret not in text
    assert row.after["players"] == 1 and row.after["invitations"] == 1
    # only the person.erase row is new for an already-withdrawn-free case; seat release
    # rows (registration.withdraw) are the ordinary, personal-data-free ones
    assert AuditLog.objects.count() - before == 2  # person.erase + registration.withdraw


def test_a_second_run_changes_nothing_and_logs_nothing(game):
    set_phase(Phase.REGISTRATION)
    registration, _ = register_sara(game)
    erase("--phone", PHONE, "--yes")
    n = AuditLog.objects.count()
    out = erase("--player-id", str(registration.player_id), "--yes")
    assert "already" in out.lower()
    assert AuditLog.objects.count() == n
    assert AuditLog.objects.filter(action="person.erase").count() == 1


def test_works_in_every_phase(game):
    for phase in (Phase.PRE, Phase.VOTE, Phase.PERMITS, Phase.REGISTRATION, Phase.EVENT):
        set_phase(phase)
        player = make_player(40 + list(Phase).index(phase), full_name="Temp Name")
        erase("--player-id", str(player.pk), "--yes")
        player.refresh_from_db()
        assert player.full_name == f"player-{player.pk}"
    set_phase(Phase.ARCHIVE)
    player = make_player(60, full_name="Temp Name")
    erase("--player-id", str(player.pk), "--yes")
    player.refresh_from_db()
    assert player.full_name == f"player-{player.pk}"


# ------------------------------------------------------------------ the person's vote (A3)

# What a ballot keeps after erasure: everything but the three identity fields.
IDENTITY = ("voter_name", "voter_phone", "voter_email")


def cast(
    games,
    *,
    token="tok-sara",
    phone=NORMALIZED,
    email=EMAIL,
    name=NAME,
    ip="198.51.100.1",
    solved=True,
    team=(True, 3),
):
    """A ballot through the real service, so it has choices, hashes and a status."""
    return vote_services.cast_ballot(
        voter_token=token,
        choice_ids=[games[0].pk],
        turnstile_ok=solved,
        ip=ip,
        ua=f"ua-{token}",
        voter_name=name,
        voter_phone=phone,
        voter_email=email,
        has_team=team[0],
        team_size=team[1],
    )


def kept(ballot):
    """Every stored field except the identity, plus the chosen games."""
    row = Ballot.objects.filter(pk=ballot.pk).values().get()
    for field in IDENTITY:
        row.pop(field)
    row["games"] = sorted(
        BallotChoice.objects.filter(ballot=ballot).values_list("game_id", flat=True)
    )
    return row


def test_phone_in_another_spelling_erases_the_ballot(candidate_games):
    ballot = cast(candidate_games)
    erase("--phone", "+966 55 123 4567", "--yes")
    ballot.refresh_from_db()
    assert (ballot.voter_name, ballot.voter_phone, ballot.voter_email) == ("", "", "")


def test_email_with_other_case_and_a_fullwidth_domain_erases_the_ballot(candidate_games):
    ballot = cast(candidate_games, email="Sara.Otaibi@example.com", phone="+966559990000")
    erase("--email", "SARA.OTAIBI@ＥＸＡＭＰＬＥ.COM", "--yes")
    ballot.refresh_from_db()
    assert (ballot.voter_name, ballot.voter_phone, ballot.voter_email) == ("", "", "")


def test_a_person_known_only_from_a_ballot_is_erased_not_an_error(candidate_games):
    ballot = cast(candidate_games)
    assert not Player.objects.exists()
    out = erase("--phone", PHONE, "--yes")
    assert "Erased" in out and "1 ballot(s) [" + str(ballot.pk) + "]" in out
    ballot.refresh_from_db()
    assert ballot.voter_phone == ""
    # the second run finds nothing, like any unknown person, and logs nothing
    n = AuditLog.objects.count()
    with pytest.raises(CommandError, match="nothing"):
        erase("--phone", PHONE, "--yes")
    assert AuditLog.objects.count() == n


def test_the_ballot_keeps_everything_but_the_three_identity_fields(candidate_games):
    counted = cast(candidate_games, token="t1")
    held = cast(
        candidate_games,
        token="t2",
        phone="+966550000011",
        email="held@example.com",
        solved=False,
        team=(False, None),
    )
    before = {b.pk: kept(b) for b in (counted, held)}
    assert before[held.pk]["status"] == "held" and before[held.pk]["held_reason"] == "turnstile"

    erase("--phone", PHONE, "--yes")
    erase("--email", "HELD@example.com", "--yes")

    for b in (counted, held):
        assert kept(b) == before[b.pk]  # field by field: status, team answer, hashes, ASN,
        # signals, reasons, created_at and the choices are untouched
        b.refresh_from_db()
        assert (b.voter_name, b.voter_phone, b.voter_email) == ("", "", "")


def test_the_tally_is_identical_before_and_after(candidate_games):
    cast(candidate_games, token="t1")  # counted
    cast(candidate_games, token="t2", phone="+966550000011", email="h@example.com", solved=False)
    before = vote_services.tally()
    assert before["counted"] == 1 and before["held"] == 1

    erase("--phone", PHONE, "--yes")
    erase("--phone", "0550000011", "--yes")

    assert vote_services.tally() == before


def test_another_persons_ballot_is_not_touched(candidate_games):
    cast(candidate_games, token="t1")
    other = cast(
        candidate_games,
        token="t2",
        phone="+966550000022",
        email="other@example.com",
        name="Someone Else",
        ip="198.51.100.2",
    )
    erase("--phone", PHONE, "--yes")
    other.refresh_from_db()
    assert (other.voter_name, other.voter_phone, other.voter_email) == (
        "Someone Else",
        "+966550000022",
        "other@example.com",
    )


def test_a_phone_selector_does_not_match_by_email_and_an_email_selector_not_by_phone(
    candidate_games,
):
    cast(candidate_games, token="t1")
    same_email = cast(
        candidate_games, token="t2", phone="+966550000033", ip="198.51.100.2", solved=False
    )  # same email as Sara, other phone (unsolved, so it can exist)
    erase("--phone", PHONE, "--yes")
    same_email.refresh_from_db()
    assert same_email.voter_email == EMAIL and same_email.voter_phone == "+966550000033"


def test_email_selector_looks_at_ballots_only_not_players(game, candidate_games):
    set_phase(Phase.REGISTRATION)
    register_sara(game)  # a player with EMAIL, no ballot
    with pytest.raises(CommandError, match="nothing"):
        erase("--email", EMAIL, "--yes")
    assert Player.objects.get().full_name == NAME
    ballot = cast(candidate_games, phone="+966550000044")
    erase("--email", EMAIL, "--yes")
    ballot.refresh_from_db()
    assert ballot.voter_email == ""
    assert Player.objects.get().full_name == NAME and Player.objects.get().email == EMAIL


def test_an_invalid_email_is_an_error_and_changes_nothing(candidate_games):
    ballot = cast(candidate_games)
    for bad in ("not-an-email", "a@b@c", "@example.com", "x@"):
        with pytest.raises(CommandError, match="valid email"):
            erase("--email", bad, "--yes")
    ballot.refresh_from_db()
    assert ballot.voter_email == EMAIL


def test_report_only_changes_nothing_for_a_ballot(candidate_games):
    ballot = cast(candidate_games)
    out = erase("--phone", PHONE)
    assert "Would erase" in out and "1 ballot(s)" in out and "--yes" in out
    ballot.refresh_from_db()
    assert (ballot.voter_name, ballot.voter_phone, ballot.voter_email) == (NAME, NORMALIZED, EMAIL)
    assert not AuditLog.objects.filter(action="person.erase").exists()


def test_report_and_audit_row_carry_ballot_ids_and_no_personal_data(candidate_games):
    first = cast(candidate_games, token="t1")
    second = cast(
        candidate_games, token="t2", phone="+966550000055", ip="198.51.100.2", solved=False
    )  # same email, unsolved
    report = erase("--email", "sara.otaibi@example.com", "--yes")
    audit_row = AuditLog.objects.get(action="person.erase")

    ids = sorted([first.pk, second.pk])
    assert f"2 ballot(s) {ids}" in report
    assert audit_row.after["ballots"] == 2 and audit_row.after["ballot_ids"] == ids
    assert "ballots=2" in audit_row.object_id
    text = report + json.dumps(
        [audit_row.object_id, audit_row.model, audit_row.before, audit_row.after],
        ensure_ascii=False,
    )
    for secret in (NAME, EMAIL, EMAIL.upper(), NORMALIZED, PHONE, "5512", "+966550000055"):
        assert secret not in text


def test_player_id_selector_also_blanks_that_players_ballot_by_phone(game, candidate_games):
    set_phase(Phase.REGISTRATION)
    registration, _ = register_sara(game)
    ballot = cast(candidate_games)  # voted with the same (normalised) phone
    other = cast(
        candidate_games,
        token="t2",
        phone="+966550000066",
        email="o@example.com",
        name="Other",
        ip="198.51.100.2",
    )

    out = erase("--player-id", str(registration.player_id), "--yes")

    assert f"1 ballot(s) [{ballot.pk}]" in out
    ballot.refresh_from_db()
    other.refresh_from_db()
    assert (ballot.voter_name, ballot.voter_phone, ballot.voter_email) == ("", "", "")
    assert other.voter_name == "Other"
    row = AuditLog.objects.get(action="person.erase")
    assert row.after["ballot_ids"] == [ballot.pk]
    # a second run by phone finds the player already erased and no ballot left: already done
    n = AuditLog.objects.count()
    assert "already" in erase("--player-id", str(registration.player_id), "--yes").lower()
    assert AuditLog.objects.count() == n


def test_invitation_selector_blanks_the_ballot_with_the_invitations_phone(candidate_games):
    inv = make_invitation()  # contact_phone is NORMALIZED
    ballot = cast(candidate_games)
    erase("--invitation-id", str(inv.pk), "--yes")
    ballot.refresh_from_db()
    assert ballot.voter_phone == ""


def test_what_the_vote_form_stored_is_what_the_email_selector_finds(
    client, phase_vote, candidate_games, settings
):
    """The form and the command share one normalisation (voting.forms.normalize_email):
    a ballot posted through the real form with a full-width domain is found by an
    ASCII, other-case spelling of the same address."""
    settings.TURNSTILE_ENABLED = False
    client.get("/vote/")
    response = client.post(
        "/vote/",
        {
            "choices": [str(candidate_games[0].pk)],
            "full_name": NAME,
            "phone": PHONE,
            "email": "Sara.Otaibi@ＥＸＡＭＰＬＥ.com",
            "consent": "on",
            "has_team": "no",
        },
    )
    assert response.status_code == 200
    ballot = Ballot.objects.get()
    assert ballot.voter_email == "Sara.Otaibi@example.com"

    erase("--email", "sara.OTAIBI@Example.COM", "--yes")

    ballot.refresh_from_db()
    assert (ballot.voter_name, ballot.voter_phone, ballot.voter_email) == ("", "", "")


def test_email_is_compared_like_the_ballot_constraint_not_like_iexact(candidate_games):
    """Lower() in the database, as in the unique constraint: "ſ" (long s) and "s" are one
    letter to UPPER()/iexact but two people to the constraint, so erasing "sara@..." must
    not blank the ballot of "ſara@..." (a locale without that mapping passes either way)."""
    mine = cast(candidate_games, token="t1", email="sara@example.com", phone="+966550000071")
    theirs = cast(
        candidate_games,
        token="t2",
        email="ſara@example.com",
        phone="+966550000072",
        ip="198.51.100.2",
    )
    erase("--email", "SARA@example.com", "--yes")
    mine.refresh_from_db()
    theirs.refresh_from_db()
    assert mine.voter_email == ""
    assert theirs.voter_email == "ſara@example.com"
