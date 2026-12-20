"""Voting critical tests (docs/testing.md → Voting)."""

import pytest
from django.test import override_settings

from conftest import set_phase
from core.models import AuditLog, Game
from core.phases import Phase
from voting import services
from voting.models import Ballot

pytestmark = pytest.mark.django_db

IP = "203.0.113.7"
UA = "Mozilla/5.0 test"


def cast(games, token="tok-1", turnstile=True, ip=IP, ua=UA, asn=None, **voter):
    return services.cast_ballot(
        voter_token=token,
        choice_ids=[g.pk for g in games[:1]],
        turnstile_ok=turnstile,
        ip=ip,
        ua=ua,
        asn=asn,
        **voter,
    )


def voter_fields(i=0):
    """Distinct, valid voter identity per i (one vote per person — unique email/phone).
    has_team: the team question (2026-12-16) is required on every ballot."""
    return {
        "full_name": f"زائر {i}",
        "phone": f"05123456{i:02d}",
        "email": f"voter{i}@example.com",
        "consent": "on",
        "has_team": "no",
    }


def test_one_ballot_per_token(candidate_games):
    cast(candidate_games, token="tok-x")
    with pytest.raises(services.AlreadyVoted):
        cast(candidate_games, token="tok-x")
    assert Ballot.objects.count() == 1


def test_one_ballot_per_email_case_insensitive(candidate_games):
    """One vote per person (vote definition 2026-12-16): the same email from a second
    browser (new token) is refused; case of the local part does not make a new person."""
    cast(candidate_games, token="t1", voter_email="someone@example.com")
    with pytest.raises(services.AlreadyVoted):
        cast(candidate_games, token="t2", voter_email="SomeOne@example.com")
    assert Ballot.objects.count() == 1


def test_one_ballot_per_phone(candidate_games):
    cast(candidate_games, token="t1", voter_phone="+966512345678")
    with pytest.raises(services.AlreadyVoted):
        cast(candidate_games, token="t2", voter_phone="+966512345678")
    assert Ballot.objects.count() == 1


def test_ballot_choice_count_enforced(candidate_games):
    """Exactly one game per ballot (CHOICES_PER_BALLOT=1): zero or two are refused."""
    with pytest.raises(services.InvalidChoices):
        services.cast_ballot(voter_token="t", choice_ids=[], turnstile_ok=True, ip=IP, ua=UA)
    with pytest.raises(services.InvalidChoices):
        services.cast_ballot(
            voter_token="t",
            choice_ids=[g.pk for g in candidate_games[:2]],
            turnstile_ok=True,
            ip=IP,
            ua=UA,
        )
    assert Ballot.objects.count() == 0


def test_choice_must_be_candidate_game(candidate_games):
    confirmed = Game.objects.create(slug="conf", name_ar="x", status=Game.Status.CONFIRMED)
    with pytest.raises(services.InvalidChoices):
        services.cast_ballot(
            voter_token="t",
            choice_ids=[confirmed.pk],
            turnstile_ok=True,
            ip=IP,
            ua=UA,
        )


def test_turnstile_fail_goes_to_held(candidate_games):
    ballot = cast(candidate_games, token="t1", turnstile=False)
    assert ballot.status == Ballot.Status.HELD
    assert ballot.held_reason == "turnstile"
    # Unreachable (None) is also held, never rejected.
    ballot2 = cast(candidate_games, token="t2", turnstile=None)
    assert ballot2.status == Ballot.Status.HELD


def test_datacenter_asn_held(candidate_games):
    ballot = cast(candidate_games, token="t1", asn=16509)  # AWS
    assert ballot.status == Ballot.Status.HELD
    assert ballot.held_reason == "datacenter"


@override_settings(VOTE_UA_IP_10MIN_LIMIT=100)  # isolate the IP rule
def test_ip_burst_held(candidate_games):
    for i in range(5):
        b = cast(candidate_games, token=f"t{i}", ua=f"ua-{i}")
        assert b.status == Ballot.Status.COUNTED
    sixth = cast(candidate_games, token="t-6", ua="ua-6")
    assert sixth.status == Ballot.Status.HELD
    assert sixth.held_reason == "ip_burst"


def test_ua_ip_burst_held(candidate_games):
    for i in range(3):
        b = cast(candidate_games, token=f"t{i}")
        assert b.status == Ballot.Status.COUNTED
    fourth = cast(candidate_games, token="t-4")
    assert fourth.status == Ballot.Status.HELD
    assert fourth.held_reason == "ua_burst"


def test_no_raw_ip_stored(candidate_games):
    cast(candidate_games, token="t1")
    ballot = Ballot.objects.get()
    for field in ("token_hash", "ip_hash", "ua_hash", "held_reason"):
        assert IP not in (getattr(ballot, field) or "")
        assert UA not in (getattr(ballot, field) or "")
    assert IP not in str(ballot.signals)


def test_vote_phase_gate(client, candidate_games):
    """POST outside the window -> 403, no row, even with a valid cookie."""
    set_phase(Phase.VOTE)
    client.get("/vote/")  # obtain the voter cookie while the window is open
    payload = {"choices": [candidate_games[0].pk], **voter_fields(0)}
    set_phase(Phase.PRE)
    assert client.post("/vote/", payload).status_code == 403
    set_phase(Phase.PERMITS)
    assert client.post("/vote/", payload).status_code == 403
    assert Ballot.objects.count() == 0


def test_vote_view_end_to_end(client, phase_vote, candidate_games):
    """GET issues the cookie; POST creates a counted ballot (Turnstile disabled
    in tests = treated as passed); duplicate POST shows the already-voted page."""
    client.get("/vote/")
    response = client.post("/vote/", {"choices": [candidate_games[0].pk], **voter_fields(1)})
    assert response.status_code == 200
    ballot = Ballot.objects.get(status=Ballot.Status.COUNTED)
    # The form normalized before storing: phone to +9665…, email domain lower-cased.
    assert ballot.voter_phone == "+966512345601"
    assert ballot.voter_email == "voter1@example.com"
    assert ballot.voter_name == "زائر 1"
    response = client.post("/vote/", {"choices": [candidate_games[0].pk], **voter_fields(2)})
    assert Ballot.objects.count() == 1  # AlreadyVoted path (same browser token)


def test_vote_view_requires_voter_details(client, phase_vote, candidate_games):
    """Missing name/phone/email/consent -> 400 with field errors, no ballot."""
    client.get("/vote/")
    response = client.post("/vote/", {"choices": [candidate_games[0].pk]})
    assert response.status_code == 400
    assert not Ballot.objects.exists()


def test_vote_view_shows_field_errors_in_arabic(client, phase_vote, candidate_games):
    """Wrong phone/email -> 400 with the Arabic message under each field; the typed
    values survive so the visitor only fixes the wrong one (main.js then scrolls to
    the first error)."""
    from core.content import CONTENT

    client.get("/vote/")
    fields = voter_fields(8)
    fields["phone"] = "123"
    fields["email"] = "not-an-email"
    response = client.post("/vote/", {"choices": [candidate_games[0].pk], **fields})
    assert response.status_code == 400
    body = response.content.decode()
    assert CONTENT["ERR_PHONE_INVALID"] in body
    assert CONTENT["ERR_EMAIL_INVALID"] in body
    assert "زائر 8" in body  # the typed name survives the rejected submit
    assert not Ballot.objects.exists()


def test_vote_view_rejects_second_vote_same_email(phase_vote, candidate_games):
    """A second browser (fresh client = fresh token) with the same email sees the
    already-voted page and no second ballot is stored."""
    from django.test import Client

    first = Client()
    first.get("/vote/")
    first.post("/vote/", {"choices": [candidate_games[0].pk], **voter_fields(3)})
    assert Ballot.objects.count() == 1

    second = Client()
    second.get("/vote/")
    fields = voter_fields(4)
    fields["email"] = voter_fields(3)["email"]  # same person, different phone
    fields["phone"] = voter_fields(4)["phone"]
    response = second.post("/vote/", {"choices": [candidate_games[1].pk], **fields})
    assert response.status_code == 200
    assert "التصويت مسبق" in response.content.decode()  # VOTE_DUP page
    assert Ballot.objects.count() == 1


def test_team_question_required(client, phase_vote, candidate_games):
    """Every ballot answers the team question; «نعم» also needs the team size."""
    client.get("/vote/")
    base = {"choices": [candidate_games[0].pk], **voter_fields(5)}
    del base["has_team"]
    assert client.post("/vote/", base).status_code == 400  # no answer
    assert client.post("/vote/", {**base, "has_team": "yes"}).status_code == 400  # no size
    # Above the cap (max 5 — 2026-12-16): not a valid choice.
    post = {**base, "has_team": "yes", "team_size": "6"}
    assert client.post("/vote/", post).status_code == 400
    assert not Ballot.objects.exists()
    response = client.post("/vote/", {**base, "has_team": "yes", "team_size": "3"})
    assert response.status_code == 200
    ballot = Ballot.objects.get()
    assert ballot.has_team is True
    assert ballot.team_size == 3


def test_team_answer_no_clears_size(client, phase_vote, candidate_games):
    """«لا» stores False and never a team size: the size row is hidden by JS after
    «لا» but still posts without JS, so a stray value must be discarded."""
    client.get("/vote/")
    client.post(
        "/vote/",
        {"choices": [candidate_games[0].pk], "team_size": "2", **voter_fields(6)},
    )
    ballot = Ballot.objects.get()
    assert ballot.has_team is False
    assert ballot.team_size is None


def test_tally_hidden_during_vote(client, phase_vote, candidate_games):
    assert b"<table>" not in client.get("/vote/results/").content


def test_bulk_invalidate_audited(admin_user, candidate_games):
    from django.contrib.admin.sites import site

    from voting.admin import BallotAdmin
    from voting.models import Ballot as B

    for i in range(3):
        cast(candidate_games, token=f"t{i}", ua=f"ua-{i}", ip=f"198.51.100.{i}")
    model_admin = BallotAdmin(B, site)

    class Req:
        user = admin_user

    model_admin.mark_invalidated(Req(), B.objects.all())
    assert B.objects.filter(status=B.Status.INVALIDATED).count() == 3
    logs = AuditLog.objects.filter(action="ballot.invalidate")
    assert logs.count() == 3
    assert all(log.actor == admin_user for log in logs)
