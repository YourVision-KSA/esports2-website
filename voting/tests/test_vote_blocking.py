"""Vote blocking (review 2026-12-16, README section A1).

The ballot's phone and email are typed, not verified. Before the fix, anyone could submit
someone else's phone and email with an unsolved Turnstile: the ballot was HELD but took
the unique slot, so the real person was refused for good, and invalidating the squatter
did not free it. The two unique constraints now cover only live (not invalidated),
solved ballots; BallotAdmin counts a ballot only if no counted ballot has the same
identity; BallotAdmin._bulk skips a row the database refuses instead of failing.

Every test here fails without that change (mutation table in the task report).
"""

import pytest
from django.contrib.messages import get_messages
from django.test import Client, override_settings
from django.utils.crypto import get_random_string

from conftest import run_concurrently
from core.content import CONTENT
from core.models import AuditLog, Game
from voting import services
from voting.asns import DATACENTER_ASNS
from voting.models import Ballot

pytestmark = pytest.mark.django_db

SQUATTER_NET = "203.0.113.66"
VICTIM_NET = "198.51.100.10"

PHONE = "0551112222"
PHONE_STORED = "+966551112222"
EMAIL = "victim@example.com"
OTHER_PHONE = "0553334444"
OTHER_EMAIL = "someone.else@example.com"

DONE = CONTENT["VOTE_DONE"]
DUP = CONTENT["VOTE_DUP"]


@pytest.fixture(autouse=True)
def solved_only_for_the_word_solved(monkeypatch):
    """Turnstile on, and only the token "solved" passes (the verify call is the only
    thing mocked; the real view, form and database do the rest)."""
    monkeypatch.setattr("core.turnstile.verify", lambda token, ip="": token == "solved")
    with override_settings(TURNSTILE_ENABLED=True, REQUIRE_2FA=False):
        yield


def post_vote(game, phone, email, *, ip, solved, name="زائر"):
    """One visitor: a fresh browser (own cookie) on `ip`, through the real /vote/ view."""
    client = Client()
    client.get("/vote/", REMOTE_ADDR=ip)
    return client.post(
        "/vote/",
        {
            "choices": [str(game.pk)],
            "full_name": name,
            "phone": phone,
            "email": email,
            "consent": "on",
            "has_team": "no",
            "cf-turnstile-response": "solved" if solved else "",
        },
        REMOTE_ADDR=ip,
    )


def outcome(response):
    body = response.content.decode()
    if DUP in body:
        return "DUP"
    if DONE in body:
        return "DONE"
    return f"other {response.status_code}"


_serial = iter(range(1, 10_000))


def make_ballot(*, phone="", email="", status="held", solved=False, **extra):
    """A stored ballot, bypassing the view (admin tests need exact states)."""
    n = next(_serial)
    fields = dict(
        token_hash=f"tok-{n:05d}-{get_random_string(8)}",
        ip_hash=f"ip-{n}",
        ua_hash=f"ua-{n}",
        voter_name=f"voter {n}",
        voter_phone=phone,
        voter_email=email,
        status=status,
        turnstile_passed=solved,
    )
    fields.update(extra)
    return Ballot.objects.create(**fields)


# The real voter spells the same identity differently from the squatter. Each row is one
# real voter: (phone typed, email typed).
REAL_VOTERS = [
    pytest.param(PHONE, EMAIL, id="same-phone-same-email"),
    pytest.param("+966 55 111 2222", "Victim@Example.com", id="phone-spaced-email-local-case"),
    pytest.param("٠٥٥١١١٢٢٢٢", "victim@EXAMPLE.COM", id="arabic-digits-upper-domain"),
    pytest.param(PHONE, "victim@ｅｘａｍｐｌｅ.com", id="fullwidth-domain"),
    # one identifier each, so removing the condition from only one constraint is caught
    pytest.param(PHONE, OTHER_EMAIL, id="only-the-phone-collides"),
    pytest.param(OTHER_PHONE, "VICTIM@example.com", id="only-the-email-collides"),
]


# ------------------------------------------------------- unsolved squatter, then the real voter


@pytest.mark.parametrize("phone, email", REAL_VOTERS)
def test_unsolved_squatter_does_not_lock_the_real_voter_out(
    phone, email, phase_vote, candidate_games
):
    game = candidate_games[0]
    squatter = post_vote(game, PHONE, EMAIL, ip=SQUATTER_NET, solved=False)
    assert outcome(squatter) == "DONE"  # the squatter sees the ordinary success page
    held = Ballot.objects.get()
    assert (held.status, held.turnstile_passed) == (Ballot.Status.HELD, False)

    real = post_vote(game, phone, email, ip=VICTIM_NET, solved=True, name="صاحب الرقم")

    assert outcome(real) == "DONE"  # success page, not VOTE-DUP
    mine = Ballot.objects.get(voter_name="صاحب الرقم")
    assert (mine.status, mine.turnstile_passed) == (Ballot.Status.COUNTED, True)
    assert Ballot.objects.count() == 2
    assert services.tally()["counted"] == 1


def test_a_solved_ballot_that_comes_after_an_unsolved_one_is_not_hidden_by_it(
    phase_vote, candidate_games
):
    """The other order: the real voter first, then someone probing with an unsolved
    challenge. The probe is stored HELD (no collision, so no "already voted" answer)."""
    game = candidate_games[0]
    assert outcome(post_vote(game, PHONE, EMAIL, ip=VICTIM_NET, solved=True)) == "DONE"
    probe = post_vote(game, PHONE, EMAIL, ip=SQUATTER_NET, solved=False)
    assert outcome(probe) == "DONE"
    assert sorted(Ballot.objects.values_list("status", flat=True)) == ["counted", "held"]
    assert services.tally()["counted"] == 1


# ------------------------------------------------------- invalidated squatter, then the real voter


def invalidate_through_admin(admin_client, *ballots):
    response = admin_client.post(
        "/staff/voting/ballot/",
        {"action": "mark_invalidated", "_selected_action": [b.pk for b in ballots]},
        follow=True,
    )
    assert response.status_code == 200
    return response


@pytest.mark.parametrize("phone, email", REAL_VOTERS)
def test_invalidating_a_solved_squatter_frees_the_identity(
    admin_client, phone, email, phase_vote, candidate_games
):
    game = candidate_games[0]
    # a SOLVED squatter (so it holds the slot) on a network the real voter does not share
    assert outcome(post_vote(game, PHONE, EMAIL, ip="203.0.113.9", solved=True)) == "DONE"
    squatter = Ballot.objects.get()
    assert squatter.status == Ballot.Status.COUNTED
    # staff invalidate it
    invalidate_through_admin(admin_client, squatter)
    squatter.refresh_from_db()
    assert squatter.status == Ballot.Status.INVALIDATED

    real = post_vote(game, phone, email, ip=VICTIM_NET, solved=True, name="صاحب الرقم")

    assert outcome(real) == "DONE"
    assert Ballot.objects.get(voter_name="صاحب الرقم").status == Ballot.Status.COUNTED
    assert services.tally()["counted"] == 1


# ------------------------------------------------------- a second LIVE solved ballot is refused


def test_second_solved_ballot_with_the_same_phone_is_still_refused(phase_vote, candidate_games):
    game = candidate_games[0]
    assert outcome(post_vote(game, PHONE, EMAIL, ip=VICTIM_NET, solved=True)) == "DONE"
    again = post_vote(game, "+966 55 111 2222", OTHER_EMAIL, ip="198.51.100.11", solved=True)
    assert outcome(again) == "DUP"
    assert Ballot.objects.count() == 1


def test_second_solved_ballot_with_the_same_email_in_other_case_is_still_refused(
    phase_vote, candidate_games
):
    game = candidate_games[0]
    assert outcome(post_vote(game, PHONE, EMAIL, ip=VICTIM_NET, solved=True)) == "DONE"
    again = post_vote(game, OTHER_PHONE, "VICTIM@Example.com", ip="198.51.100.11", solved=True)
    assert outcome(again) == "DUP"
    assert Ballot.objects.count() == 1


def test_a_solved_ballot_held_for_datacenter_still_blocks_the_identity(phase_vote, candidate_games):
    """HELD is a review bucket, not a free slot: a solved ballot from a datacenter ASN is
    live, and a second solved ballot with the same phone or email is refused."""
    game = candidate_games[0]
    datacenter_asn = next(iter(DATACENTER_ASNS))
    first = services.cast_ballot(
        voter_token="tok-dc",
        choice_ids=[game.pk],
        turnstile_ok=True,
        ip=VICTIM_NET,
        ua="ua-dc",
        asn=datacenter_asn,
        voter_name="x",
        voter_phone=PHONE_STORED,
        voter_email=EMAIL,
    )
    assert (first.status, first.held_reason) == (Ballot.Status.HELD, "datacenter")
    with pytest.raises(services.AlreadyVoted):
        services.cast_ballot(
            voter_token="tok-2",
            choice_ids=[game.pk],
            turnstile_ok=True,
            ip="198.51.100.11",
            ua="ua-2",
            voter_name="y",
            voter_phone=PHONE_STORED,
            voter_email=OTHER_EMAIL,
        )
    with pytest.raises(services.AlreadyVoted):
        services.cast_ballot(
            voter_token="tok-3",
            choice_ids=[game.pk],
            turnstile_ok=True,
            ip="198.51.100.12",
            ua="ua-3",
            voter_name="z",
            voter_phone="+966553334444",
            voter_email="Victim@example.com",
        )
    assert Ballot.objects.count() == 1


# ------------------------------------------------------- the race


@pytest.mark.concurrency
@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("shared", ["phone", "email"])
def test_eight_parallel_solved_ballots_for_one_identity_store_exactly_one(shared):
    """Different networks, so the per-network advisory lock does not serialise them: the
    partial unique index is what keeps the count at one."""
    game = Game.objects.create(slug="race", name_ar="سباق", status=Game.Status.CANDIDATE)

    def attempt(i):
        # the shared identifier is spelled differently per thread where the rule allows
        if shared == "phone":
            phone, email = PHONE_STORED, f"racer{i}@example.com"
        else:
            phone, email = f"+96655{i:07d}", (EMAIL.upper() if i % 2 else EMAIL)
        return lambda: services.cast_ballot(
            voter_token=f"tok-{i}",
            choice_ids=[game.pk],
            turnstile_ok=True,
            ip=f"192.0.2.{i + 1}",
            ua=f"ua-{i}",
            voter_name=f"racer {i}",
            voter_phone=phone,
            voter_email=email,
        )

    results = run_concurrently(*[attempt(i) for i in range(8)])

    errors = [exc for _, exc in results if exc is not None]
    assert all(isinstance(exc, services.AlreadyVoted) for exc in errors), errors
    assert len(errors) == 7
    assert Ballot.objects.count() == 1


# ------------------------------------------------------- admin: skip, warn, audit


def bulk(admin_client, action, *ballots):
    response = admin_client.post(
        "/staff/voting/ballot/",
        {"action": action, "_selected_action": [b.pk for b in ballots]},
        follow=True,
    )
    return response, [str(m) for m in get_messages(response.wsgi_request)]


def audit_rows(action, ballot):
    return AuditLog.objects.filter(action=action, object_id=str(ballot.pk))


def test_recounting_an_invalidated_squatter_next_to_a_live_ballot_is_skipped_with_a_warning(
    admin_client,
):
    """The real voter's ballot is HELD for datacenter (solved, live) and the squatter's
    is invalidated: counting the squatter would put two live ballots on one phone, which
    the database refuses. The action must not fail, must not change the squatter, must
    not audit it, and must still update the other selected rows."""
    first_ok = make_ballot(phone="+966550000001", email="a@example.com", solved=True)
    live_real = make_ballot(phone=PHONE_STORED, email=EMAIL, solved=True, status="held")
    squatter = make_ballot(
        phone=PHONE_STORED,
        email="other.mail@example.com",
        solved=True,
        status="invalidated",
        invalidated_reason="staff_bulk",
    )
    last_ok = make_ballot(phone="+966550000002", email="b@example.com", solved=True)

    response, messages_shown = bulk(admin_client, "mark_counted", first_ok, squatter, last_ok)

    assert response.status_code == 200
    warnings = [m for m in messages_shown if "skipped" in m]
    assert len(warnings) == 1
    assert "1 ballot(s) skipped" in warnings[0] and str(squatter.pk) in warnings[0]
    for secret in (PHONE, PHONE_STORED, EMAIL, "other.mail@example.com"):
        assert secret not in warnings[0] and secret not in response.content.decode()
    squatter.refresh_from_db()
    assert squatter.status == Ballot.Status.INVALIDATED
    assert not audit_rows("ballot.count", squatter).exists()
    for ok in (first_ok, last_ok):
        ok.refresh_from_db()
        assert ok.status == Ballot.Status.COUNTED
        assert audit_rows("ballot.count", ok).count() == 1  # exactly one audit row
    live_real.refresh_from_db()
    assert live_real.status == Ballot.Status.HELD  # not selected, not touched


def test_holding_an_invalidated_squatter_next_to_a_live_ballot_is_skipped_too(admin_client):
    make_ballot(phone=PHONE_STORED, email=EMAIL, solved=True, status="counted")
    squatter = make_ballot(
        phone=PHONE_STORED, email="x@example.com", solved=True, status="invalidated"
    )

    response, messages_shown = bulk(admin_client, "mark_held", squatter)

    assert response.status_code == 200
    assert any("skipped" in m and str(squatter.pk) in m for m in messages_shown)
    squatter.refresh_from_db()
    assert squatter.status == Ballot.Status.INVALIDATED
    assert not audit_rows("ballot.hold", squatter).exists()


def test_a_bulk_action_with_nothing_to_skip_shows_no_warning(admin_client):
    ballots = [make_ballot(phone=f"+96655000010{i}", solved=True) for i in range(2)]
    response, messages_shown = bulk(admin_client, "mark_invalidated", *ballots)
    assert response.status_code == 200
    assert not any("skipped" in m for m in messages_shown)
    assert Ballot.objects.filter(status="invalidated").count() == 2
    assert AuditLog.objects.filter(action="ballot.invalidate").count() == 2


# ------------------------------------------------------- admin: mark_counted and unsolved twins


def test_counting_a_held_unsolved_ballot_is_refused_when_the_phone_is_already_counted(
    admin_client,
):
    make_ballot(phone=PHONE_STORED, email=EMAIL, solved=True, status="counted")
    squatter = make_ballot(phone=PHONE_STORED, email="s@example.com", solved=False, status="held")

    response, messages_shown = bulk(admin_client, "mark_counted", squatter)

    assert response.status_code == 200
    assert any("skipped" in m and str(squatter.pk) in m for m in messages_shown)
    squatter.refresh_from_db()
    assert squatter.status == Ballot.Status.HELD
    assert not audit_rows("ballot.count", squatter).exists()
    assert services.tally()["counted"] == 1


def test_counting_an_unsolved_ballot_is_refused_when_the_email_is_counted_in_other_case(
    admin_client,
):
    make_ballot(phone=PHONE_STORED, email="Sam.Smith@Example.com", solved=True, status="counted")
    squatter = make_ballot(
        phone="+966553334444", email="sam.smith@example.com", solved=False, status="held"
    )

    response, messages_shown = bulk(admin_client, "mark_counted", squatter)

    assert any("skipped" in m and str(squatter.pk) in m for m in messages_shown)
    squatter.refresh_from_db()
    assert squatter.status == Ballot.Status.HELD
    assert not audit_rows("ballot.count", squatter).exists()


def test_counting_an_invalidated_unsolved_ballot_checks_the_twin_too(admin_client):
    make_ballot(phone=PHONE_STORED, solved=True, status="counted")
    squatter = make_ballot(phone=PHONE_STORED, solved=False, status="invalidated")

    _, messages_shown = bulk(admin_client, "mark_counted", squatter)

    assert any("skipped" in m for m in messages_shown)
    squatter.refresh_from_db()
    assert squatter.status == Ballot.Status.INVALIDATED


def test_counting_a_held_unsolved_ballot_without_a_counted_twin_works(admin_client):
    """Control: the check refuses only a real counted twin. A HELD twin, an invalidated
    twin and blank identities do not block."""
    make_ballot(phone="+966550000003", email="held.twin@example.com", status="held")
    make_ballot(phone="+966550000004", email="gone@example.com", solved=True, status="invalidated")
    ballot = make_ballot(phone="+966550000003", email="gone@example.com", solved=False)
    blank = make_ballot(solved=False)  # erased or pre-change ballot: no identity at all
    make_ballot(solved=True, status="counted")  # a counted ballot with a blank identity

    response, messages_shown = bulk(admin_client, "mark_counted", ballot, blank)

    assert response.status_code == 200
    assert not any("skipped" in m for m in messages_shown)
    for row in (ballot, blank):
        row.refresh_from_db()
        assert row.status == Ballot.Status.COUNTED
        assert audit_rows("ballot.count", row).count() == 1


def test_two_unsolved_twins_selected_together_count_only_the_first(admin_client):
    older = make_ballot(phone=PHONE_STORED, email="Twin@Example.com", solved=False)
    newer = make_ballot(phone="+966553334444", email="twin@example.com", solved=False)

    response, messages_shown = bulk(admin_client, "mark_counted", newer, older)

    assert response.status_code == 200
    older.refresh_from_db()
    newer.refresh_from_db()
    assert (older.status, newer.status) == (Ballot.Status.COUNTED, Ballot.Status.HELD)
    assert audit_rows("ballot.count", older).count() == 1
    assert not audit_rows("ballot.count", newer).exists()
    assert sum("skipped" in m for m in messages_shown) == 1
    assert services.tally()["counted"] == 1


def test_already_counted_ballot_selected_again_is_not_refused(admin_client):
    """Re-running "count" on a counted ballot changes nothing and must not warn."""
    ballot = make_ballot(phone=PHONE_STORED, solved=True, status="counted")
    _, messages_shown = bulk(admin_client, "mark_counted", ballot)
    assert not any("skipped" in m for m in messages_shown)
    ballot.refresh_from_db()
    assert ballot.status == Ballot.Status.COUNTED


# ------------------------------------------------------- staff counted an unsolved one first


def count_through_admin(admin_client, ballot):
    _, shown = bulk(admin_client, "mark_counted", ballot)
    ballot.refresh_from_db()
    assert ballot.status == Ballot.Status.COUNTED, shown  # no counted twin yet: allowed


@pytest.mark.parametrize(
    "phone, email, label",
    [
        pytest.param(PHONE, OTHER_EMAIL, "phone", id="same-phone"),
        pytest.param(OTHER_PHONE, "VICTIM@Example.com", "email", id="same-email-other-case"),
    ],
)
def test_a_solved_ballot_after_staff_counted_an_unsolved_one_is_held_for_staff(
    admin_client, phone, email, label, phase_vote, candidate_games
):
    """The constraints ignore unsolved ballots, so after staff count a squatter's
    unsolved ballot, the real voter's solved ballot would also classify as counted: two
    counted ballots on one person. It is stored HELD with its own reason instead."""
    game = candidate_games[0]
    assert outcome(post_vote(game, PHONE, EMAIL, ip=SQUATTER_NET, solved=False)) == "DONE"
    squatter = Ballot.objects.get()
    count_through_admin(admin_client, squatter)

    real = post_vote(game, phone, email, ip=VICTIM_NET, solved=True, name="صاحب الرقم")

    assert outcome(real) == "DONE"  # held is never a rejection: the normal success page
    mine = Ballot.objects.get(voter_name="صاحب الرقم")
    assert (mine.status, mine.held_reason) == (Ballot.Status.HELD, "identity_counted")
    assert mine.turnstile_passed is True
    assert Ballot.objects.filter(status=Ballot.Status.COUNTED).count() == 1
    assert services.tally()["counted"] == 1
    # and staff cannot count it next to the other one by accident
    _, shown = bulk(admin_client, "mark_counted", mine)
    assert any("skipped" in m and str(mine.pk) in m for m in shown)
    mine.refresh_from_db()
    assert mine.status == Ballot.Status.HELD


def test_a_counted_solved_twin_still_raises_already_voted_not_a_held_row(
    phase_vote, candidate_games
):
    """Control: against a counted SOLVED twin the constraint still refuses the insert, so
    the second solved ballot gets VOTE-DUP and no row (the hold never turns it into a stored
    ballot)."""
    game = candidate_games[0]
    assert outcome(post_vote(game, PHONE, EMAIL, ip=VICTIM_NET, solved=True)) == "DONE"
    again = post_vote(game, PHONE, OTHER_EMAIL, ip="198.51.100.11", solved=True)
    assert outcome(again) == "DUP"
    assert Ballot.objects.count() == 1


def test_a_clean_solved_ballot_with_no_counted_twin_is_counted(phase_vote, candidate_games):
    """Control: the hold does not touch ordinary voters; a HELD unsolved twin (not
    counted by staff) does not hold the real voter's ballot either."""
    game = candidate_games[0]
    post_vote(game, PHONE, EMAIL, ip=SQUATTER_NET, solved=False)
    real = post_vote(game, PHONE, EMAIL, ip=VICTIM_NET, solved=True, name="صاحب الرقم")
    assert outcome(real) == "DONE"
    mine = Ballot.objects.get(voter_name="صاحب الرقم")
    assert (mine.status, mine.held_reason) == (Ballot.Status.COUNTED, "")


def test_has_counted_twin_ignores_the_ballot_itself_and_blanks():
    own = make_ballot(phone=PHONE_STORED, email=EMAIL, solved=True, status="counted")
    assert not services.has_counted_twin(phone=PHONE_STORED, email=EMAIL, exclude_pk=own.pk)
    assert services.has_counted_twin(phone=PHONE_STORED, email="")
    assert not services.has_counted_twin(phone="", email="")


def test_the_twin_check_compares_email_like_the_constraint_not_like_iexact(admin_client):
    """The unique index compares Lower(email). __iexact compares UPPER(), which calls
    "ſ" (long s) and "s" the same person while Lower() does not, so an iexact check would
    refuse to count a ballot the database itself treats as a different person. (With a
    database locale that has no such case mapping both spellings differ either way and the
    test still passes.)"""
    make_ballot(phone=PHONE_STORED, email="ſam@example.com", solved=True, status="counted")
    other = make_ballot(phone="+966553334444", email="sam@example.com", solved=False)
    _, shown = bulk(admin_client, "mark_counted", other)
    assert not any("skipped" in m for m in shown)
    other.refresh_from_db()
    assert other.status == Ballot.Status.COUNTED


# ------------------------------------------------------- the identity lock (review M1)


def test_identity_lock_keys_are_stable_and_case_blind_and_skip_blanks():
    """lock_identity takes one advisory lock per non-blank identifier: the same person
    always maps to the same key (hashlib, not hash()), an email in another letter case to
    the same key, and a blank to none."""
    from django.db import connection, transaction

    def held():
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT objid FROM pg_locks WHERE locktype = 'advisory' "
                "AND pid = pg_backend_pid() AND classid = %s ORDER BY objid",
                [services._IDENTITY_LOCK_NAMESPACE],
            )
            return [row[0] for row in cursor.fetchall()]

    def locks_for(phone, email):
        with transaction.atomic():
            before = set(held())
            services.lock_identity(phone, email)
            return sorted(set(held()) - before)

    both = locks_for(PHONE_STORED, "Sam.Smith@Example.com")
    assert len(both) == 2
    # advisory locks taken inside the test's own transaction stay held, so compare keys
    # through the helper instead of through pg_locks for the repeat cases
    key = services._identity_lock_key
    # Pinned values: a key computed with Python's per-process hash() would differ between
    # workers (and between runs), so two workers would not exclude each other.
    assert key("phone", PHONE_STORED) == 1995651317
    assert key("email", "victim@example.com") == 924170429
    assert key("phone", PHONE_STORED) != key("email", PHONE_STORED)
    assert key("phone", PHONE_STORED) != key("phone", "+966553334444")
    # signed 32-bit, as pg_advisory_xact_lock(int4, int4) needs
    assert -(2**31) <= key("email", "x@example.com") < 2**31
    # the email key is taken from the database's lower(): another spelling is the same lock
    assert locks_for("", "SAM.SMITH@example.COM") == []  # already held from `both` above
    # blanks: no lock at all, and a blank email leaves only the phone lock
    assert locks_for("", "") == []
    assert len(locks_for("+966550000077", "")) == 1
    assert len(locks_for("", "only.email@example.com")) == 1


def run_in_thread(fn):
    """Run fn in its own thread (own DB connection, closed at the end); returns the thread
    and a dict that gets "result" or "error"."""
    import threading

    from django.db import connection

    box = {}

    def target():
        try:
            box["result"] = fn()
        except Exception as exc:  # noqa: BLE001 - the test inspects it
            box["error"] = exc
        finally:
            connection.close()

    thread = threading.Thread(target=target)
    thread.start()
    return thread, box


@pytest.mark.concurrency
@pytest.mark.django_db(transaction=True)
def test_staff_counting_while_the_real_voter_casts_leaves_one_counted_ballot(monkeypatch):
    """Review M1. Staff count held unsolved ballot X (phone P); the admin's transaction is
    paused after its update, before it commits. Meanwhile the real voter's solved ballot
    with P is cast. Without the identity lock the voter's twin check sees no counted
    ballot and both end up counted; with it the voter waits for the admin's commit and is
    held (identity_counted)."""
    import threading
    import time

    from django.contrib.admin.sites import site
    from django.contrib.auth import get_user_model

    from voting.admin import BallotAdmin

    game = Game.objects.create(slug="m1", name_ar="م", status=Game.Status.CANDIDATE)
    user = get_user_model().objects.create_superuser("boss", password="x")
    x = make_ballot(phone=PHONE_STORED, email=EMAIL, solved=False, status="held")
    admin_paused, release_admin = threading.Event(), threading.Event()

    from core import audit

    real_record = audit.record

    def paused_record(*args, **kwargs):
        real_record(*args, **kwargs)  # the audit row is written inside the same transaction
        admin_paused.set()
        release_admin.wait(10)

    monkeypatch.setattr(audit, "record", paused_record)

    class Request:
        pass

    request = Request()
    request.user = user
    model_admin = BallotAdmin(Ballot, site)
    model_admin.message_user = lambda *a, **k: None

    admin_thread, admin_box = run_in_thread(
        lambda: model_admin._bulk(
            request, Ballot.objects.filter(pk=x.pk), Ballot.Status.COUNTED, "ballot.count"
        )
    )
    assert admin_paused.wait(10)
    voter_thread, voter_box = run_in_thread(
        lambda: services.cast_ballot(
            voter_token="real",
            choice_ids=[game.pk],
            turnstile_ok=True,
            ip="198.51.100.9",
            ua="ua",
            voter_name="real",
            voter_phone=PHONE_STORED,
            voter_email=EMAIL,
        )
    )
    time.sleep(0.7)  # the unfixed voter finishes in this gap; the fixed one is waiting
    release_admin.set()
    admin_thread.join(20)
    voter_thread.join(20)

    assert "error" not in admin_box and "error" not in voter_box, (admin_box, voter_box)
    counted = Ballot.objects.filter(status=Ballot.Status.COUNTED, voter_phone=PHONE_STORED)
    assert counted.count() == 1
    voter_ballot = voter_box["result"]
    assert (voter_ballot.status, voter_ballot.held_reason) == (
        Ballot.Status.HELD,
        "identity_counted",
    )


@pytest.mark.concurrency
@pytest.mark.django_db(transaction=True)
def test_the_real_voter_casting_while_staff_count_leaves_one_counted_ballot(monkeypatch):
    """The other order. The voter's solved ballot is classified COUNTED and paused before
    it commits; staff count unsolved X with the same phone meanwhile. Without the lock in
    the admin the twin check sees nothing and X is counted too; with it the admin waits
    for the voter's commit and then skips X."""
    import threading
    import time

    from django.contrib.admin.sites import site
    from django.contrib.auth import get_user_model

    from voting.admin import BallotAdmin

    game = Game.objects.create(slug="m1b", name_ar="م", status=Game.Status.CANDIDATE)
    user = get_user_model().objects.create_superuser("boss", password="x")
    x = make_ballot(phone=PHONE_STORED, email=EMAIL, solved=False, status="held")
    voter_paused, release_voter = threading.Event(), threading.Event()
    real_classify = services.classify

    def paused_classify(**kwargs):
        result = real_classify(**kwargs)
        voter_paused.set()
        release_voter.wait(10)
        return result

    monkeypatch.setattr(services, "classify", paused_classify)

    class Request:
        pass

    request = Request()
    request.user = user
    shown = []
    model_admin = BallotAdmin(Ballot, site)
    model_admin.message_user = lambda req, text, level=None: shown.append(text)

    voter_thread, voter_box = run_in_thread(
        lambda: services.cast_ballot(
            voter_token="real",
            choice_ids=[game.pk],
            turnstile_ok=True,
            ip="198.51.100.9",
            ua="ua",
            voter_name="real",
            voter_phone=PHONE_STORED,
            voter_email=EMAIL,
        )
    )
    assert voter_paused.wait(10)
    admin_thread, admin_box = run_in_thread(
        lambda: model_admin._bulk(
            request, Ballot.objects.filter(pk=x.pk), Ballot.Status.COUNTED, "ballot.count"
        )
    )
    time.sleep(0.7)
    release_voter.set()
    voter_thread.join(20)
    admin_thread.join(20)

    assert "error" not in admin_box and "error" not in voter_box, (admin_box, voter_box)
    assert voter_box["result"].status == Ballot.Status.COUNTED
    x.refresh_from_db()
    assert x.status == Ballot.Status.HELD  # skipped, not counted next to the voter's
    assert any("skipped" in text and str(x.pk) in text for text in shown)
    assert (
        Ballot.objects.filter(status=Ballot.Status.COUNTED, voter_phone=PHONE_STORED).count() == 1
    )
    assert not audit_rows("ballot.count", x).exists()


# ------------------------------------------------------- staff moves keep the reasons (L1)


def test_holding_a_ballot_sets_staff_review_but_keeps_an_earlier_reason(admin_client):
    counted = make_ballot(phone="+966550000081", solved=True, status="counted")
    already = make_ballot(
        phone="+966550000082", solved=True, status="held", held_reason="datacenter"
    )
    bulk(admin_client, "mark_held", counted, already)
    counted.refresh_from_db()
    already.refresh_from_db()
    assert (counted.status, counted.held_reason) == ("held", "staff_review")
    assert (already.status, already.held_reason) == ("held", "datacenter")  # history kept


def test_leaving_invalidated_clears_the_invalidation_but_counting_keeps_held_reason(
    admin_client, django_user_model
):
    staff = django_user_model.objects.get(username="admin")
    back_to_counted = make_ballot(
        phone="+966550000083",
        solved=True,
        status="invalidated",
        invalidated_reason="staff_bulk",
        invalidated_by=staff,
        held_reason="datacenter",
    )
    back_to_held = make_ballot(
        phone="+966550000084",
        solved=True,
        status="invalidated",
        invalidated_reason="staff_bulk",
        invalidated_by=staff,
    )
    held_stays = make_ballot(
        phone="+966550000085", solved=True, status="held", held_reason="ip_burst"
    )

    bulk(admin_client, "mark_counted", back_to_counted, held_stays)
    bulk(admin_client, "mark_held", back_to_held)

    for row in (back_to_counted, back_to_held, held_stays):
        row.refresh_from_db()
    assert back_to_counted.status == "counted"
    assert (back_to_counted.invalidated_reason, back_to_counted.invalidated_by) == ("", None)
    assert back_to_counted.held_reason == "datacenter"  # history of why it was once held
    assert back_to_held.status == "held"
    assert (back_to_held.invalidated_reason, back_to_held.invalidated_by) == ("", None)
    assert back_to_held.held_reason == "staff_review"
    assert held_stays.status == "counted" and held_stays.held_reason == "ip_burst"
    # the audit rows keep the history of the moves
    assert audit_rows("ballot.count", back_to_counted).count() == 1
    assert audit_rows("ballot.hold", back_to_held).count() == 1


def test_invalidating_sets_the_reason_and_the_staff_member(admin_client, django_user_model):
    ballot = make_ballot(phone="+966550000086", solved=True, status="counted")
    bulk(admin_client, "mark_invalidated", ballot)
    ballot.refresh_from_db()
    staff = django_user_model.objects.get(username="admin")
    assert (ballot.status, ballot.invalidated_reason, ballot.invalidated_by) == (
        "invalidated",
        "staff_bulk",
        staff,
    )


def test_a_ballot_erased_while_staff_wait_for_the_lock_is_left_alone(admin_client, monkeypatch):
    """_bulk re-reads the row after taking the identity lock. If the person was erased in
    the meantime (identity blanked) the row is skipped with the warning, not counted on
    the strength of the old values."""
    from voting import admin as ballot_admin

    ballot = make_ballot(phone=PHONE_STORED, email=EMAIL, solved=False, status="held")
    real_lock = ballot_admin.lock_identity

    def lock_then_erase(phone, email):
        real_lock(phone, email)
        Ballot.objects.filter(pk=ballot.pk).update(voter_phone="", voter_email="")

    monkeypatch.setattr(ballot_admin, "lock_identity", lock_then_erase)

    _, shown = bulk(admin_client, "mark_counted", ballot)

    assert any("skipped" in m and str(ballot.pk) in m for m in shown)
    ballot.refresh_from_db()
    assert ballot.status == Ballot.Status.HELD
    assert not audit_rows("ballot.count", ballot).exists()
