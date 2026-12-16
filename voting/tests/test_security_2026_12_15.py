"""Security review 2026-12-15 (voting): findings 1b, 3 and 4."""

from itertools import count

import pytest
from django.test import Client, override_settings

from voting import services
from voting.models import Ballot

pytestmark = pytest.mark.django_db

NAT = "198.51.100.77"


_voters = count(1)


def voter_fields():
    """A different person on every call (one vote per phone and per email)."""
    n = next(_voters)
    return {
        "full_name": f"زائر {n}",
        "phone": f"055{n:07d}",
        "email": f"ceiling-voter{n}@example.com",
        "consent": "on",
        "has_team": "no",
    }


def post_ballot(client, ids, **extra):
    client.get("/vote/", REMOTE_ADDR=extra.pop("REMOTE_ADDR", NAT))
    return client.post("/vote/", {"choices": ids, **voter_fields(), **extra}, REMOTE_ADDR=NAT)


# --------------------------------------------------------------------------- 1b


def test_huge_digit_string_in_choices_is_a_normal_bad_ballot(phase_vote, candidate_games):
    """int() refuses more than 4300 digits (ValueError → 500, before Turnstile)."""
    response = post_ballot(Client(), ["9" * 5000, "1", "2"])
    assert response.status_code == 400  # "pick N games" page, not a server error
    assert Ballot.objects.count() == 0


# --------------------------------------------------------------------------- 4


@override_settings(TURNSTILE_ENABLED=True)
def test_wrong_number_of_ticks_does_not_spend_the_turnstile_token(
    phase_vote, candidate_games, monkeypatch
):
    """docs/voting.md flow step 2: the form is validated (b) before Turnstile (d)."""
    calls = []
    monkeypatch.setattr("core.turnstile.verify", lambda token, ip="": calls.append(token) or True)
    response = post_ballot(
        Client(),
        [str(candidate_games[0].pk), str(candidate_games[1].pk)],  # 2, not 1
        **{"cf-turnstile-response": "solved"},
    )
    assert response.status_code == 400
    assert calls == []  # the visitor's solved challenge is still unspent
    assert Ballot.objects.count() == 0


@override_settings(TURNSTILE_ENABLED=True)
def test_valid_ballot_still_verifies_turnstile(phase_vote, candidate_games, monkeypatch):
    calls = []
    monkeypatch.setattr("core.turnstile.verify", lambda token, ip="": calls.append(token) or True)
    ids = [str(g.pk) for g in candidate_games[:1]]
    post_ballot(Client(), ids, **{"cf-turnstile-response": "solved"})
    assert calls == ["solved"]
    assert Ballot.objects.get().status == Ballot.Status.COUNTED


def test_bad_ticks_without_a_cookie_still_get_a_cookie_to_retry_with(phase_vote, candidate_games):
    client = Client()  # no GET first, so no voter cookie
    response = client.post("/vote/", {"choices": ["1"]}, REMOTE_ADDR=NAT)
    assert response.status_code == 400
    assert "vt" in response.cookies


# --------------------------------------------------------------------------- 3


@override_settings(TURNSTILE_ENABLED=True, VOTE_UNSOLVED_PER_NETWORK_HOUR=3)
def test_unsolved_ballots_stop_being_stored_above_the_ceiling(phase_vote, candidate_games):
    ids = [str(g.pk) for g in candidate_games[:1]]
    pages = []
    for _ in range(6):  # a loop that GETs a fresh cookie and POSTs an empty Turnstile token
        response = post_ballot(Client(), ids, **{"cf-turnstile-response": ""})
        assert response.status_code == 200
        pages.append(response.content)
    assert Ballot.objects.filter(turnstile_passed=False).count() == 3
    assert len(set(pages)) == 1  # the visitor sees the same page whether stored or not


@override_settings(TURNSTILE_ENABLED=True, VOTE_UNSOLVED_PER_NETWORK_HOUR=1)
def test_ceiling_is_per_network_and_leaves_solved_ballots_alone(
    phase_vote, candidate_games, monkeypatch
):
    ids = [str(g.pk) for g in candidate_games[:1]]
    post_ballot(Client(), ids)  # unsolved: stored (1/1)
    post_ballot(Client(), ids)  # unsolved: over the ceiling, dropped
    assert Ballot.objects.count() == 1

    # another network is not affected
    other = Client()
    other.get("/vote/", REMOTE_ADDR="203.0.113.5")
    other.post("/vote/", {"choices": ids, **voter_fields()}, REMOTE_ADDR="203.0.113.5")
    assert Ballot.objects.count() == 2

    # a solved ballot from the saturated network is still stored and counted
    monkeypatch.setattr("core.turnstile.verify", lambda token, ip="": True)
    post_ballot(Client(), ids, **{"cf-turnstile-response": "solved"})
    solved = Ballot.objects.get(turnstile_passed=True)
    assert solved.status == Ballot.Status.COUNTED


@override_settings(VOTE_UNSOLVED_PER_NETWORK_HOUR=2)
def test_ceiling_counts_the_last_hour_only_and_stores_no_raw_ip(candidate_games):
    from datetime import timedelta

    from django.utils import timezone

    from core.security import network_hash

    ids = [g.pk for g in candidate_games[:1]]

    def cast(token):
        return services.cast_ballot(
            voter_token=token, choice_ids=ids, turnstile_ok=False, ip=NAT, ua="UA"
        )

    first, second = cast("t1"), cast("t2")
    assert cast("t3") is None  # over the ceiling: nothing stored
    Ballot.objects.filter(pk=first.pk).update(created_at=timezone.now() - timedelta(hours=2))
    assert cast("t4") is not None  # the old one fell out of the window
    assert second.ip_hash == network_hash(NAT) != NAT
    assert not Ballot.objects.filter(ip_hash=NAT).exists()
