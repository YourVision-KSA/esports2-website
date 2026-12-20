"""Small back-end items from the 2026-12-16 review (README section A6): Turnstile is not
spent on a form that will be refused, CHOICES_PER_BALLOT must be 1, the ballot list can be
filtered by the team answer, and vote_report shows the team question."""

from io import StringIO

import pytest
from django.contrib.auth.models import Group, User
from django.core.checks import run_checks
from django.core.management import call_command
from django.core.management.base import SystemCheckError
from django.test import Client, override_settings

from core.content import CONTENT
from voting.models import Ballot

pytestmark = pytest.mark.django_db

NET = "198.51.100.30"


def vote_post(client, game_ids, **overrides):
    fields = {
        "full_name": "زائر",
        "phone": "0551230001",
        "email": "valid.voter@example.com",
        "consent": "on",
        "has_team": "no",
        "cf-turnstile-response": "solved",
    }
    fields.update(overrides)
    client.get("/vote/", REMOTE_ADDR=NET)
    return client.post("/vote/", {"choices": game_ids, **fields}, REMOTE_ADDR=NET)


# ------------------------------------------------------- Turnstile is spent last


@override_settings(TURNSTILE_ENABLED=True)
def test_a_bad_phone_with_valid_ticks_does_not_call_turnstile(
    phase_vote, candidate_games, monkeypatch
):
    """docs/voting.md flow: form fields (2b) are checked before Turnstile (2d), so a typo
    in the phone never burns the visitor's solved challenge."""
    calls = []
    monkeypatch.setattr("core.turnstile.verify", lambda token, ip="": calls.append(token) or True)

    response = vote_post(Client(), [str(candidate_games[0].pk)], phone="12345")

    assert response.status_code == 400
    assert CONTENT["ERR_PHONE_INVALID"] in response.content.decode()
    assert calls == []  # the challenge is still unspent
    assert Ballot.objects.count() == 0


@override_settings(TURNSTILE_ENABLED=True)
def test_control_a_valid_ballot_calls_turnstile_exactly_once(
    phase_vote, candidate_games, monkeypatch
):
    calls = []
    monkeypatch.setattr("core.turnstile.verify", lambda token, ip="": calls.append(token) or True)

    response = vote_post(Client(), [str(candidate_games[0].pk)])

    assert response.status_code == 200
    assert calls == ["solved"]
    assert Ballot.objects.get().status == Ballot.Status.COUNTED


# ------------------------------------------------------- CHOICES_PER_BALLOT is 1, and checked


def test_the_setting_is_one_and_the_check_is_silent():
    from django.conf import settings

    assert settings.CHOICES_PER_BALLOT == 1
    assert [e for e in run_checks() if e.id == "voting.E001"] == []


@pytest.mark.parametrize("value", [2, 0, 3, "1", None])
def test_any_other_value_fails_the_system_check(value):
    with override_settings(CHOICES_PER_BALLOT=value):
        errors = [e for e in run_checks() if e.id == "voting.E001"]
        assert len(errors) == 1
        assert errors[0].level >= 40  # an Error, which stops runserver and migrate
        assert "radio" in errors[0].msg


def test_manage_py_check_refuses_to_pass_with_another_value():
    with override_settings(CHOICES_PER_BALLOT=2):
        with pytest.raises(SystemCheckError, match="voting.E001"):
            call_command("check", stdout=StringIO(), stderr=StringIO())
    call_command("check", stdout=StringIO(), stderr=StringIO())  # back to 1: passes


def test_the_check_is_registered_with_django():
    """voting/apps.py imports the module in ready(); without that import the check
    function exists but never runs."""
    from django.core.checks.registry import registry

    assert "choices_per_ballot_is_one" in [c.__name__ for c in registry.registered_checks]


# ------------------------------------------------------- BallotAdmin filter by team answer


def make_ballot(n, *, status="counted", has_team=None, team_size=None, held_reason=""):
    return Ballot.objects.create(
        token_hash=f"small-{n}",
        ip_hash=f"ip-{n}",
        ua_hash="ua",
        status=status,
        held_reason=held_reason,
        turnstile_passed=True,
        has_team=has_team,
        team_size=team_size,
    )


@pytest.fixture
def staff(client, django_user_model):
    django_user_model.objects.create_superuser("boss", password="x")
    client.login(username="boss", password="x")
    return client


@override_settings(REQUIRE_2FA=False)
def test_superuser_can_filter_ballots_by_team_answer_and_size(staff):
    yes3 = make_ballot(1, has_team=True, team_size=3)
    yes5 = make_ballot(2, has_team=True, team_size=5)
    no = make_ballot(3, has_team=False)
    old = make_ballot(4)  # cast before the question: NULL

    page = staff.get("/staff/voting/ballot/").content.decode()
    assert "has_team__isnull=True" in page  # the "Unknown" choice for pre-question ballots
    assert "team_size=3" in page

    def ids(query):
        response = staff.get(f"/staff/voting/ballot/?{query}")
        assert response.status_code == 200
        return {b.pk for b in response.context["cl"].queryset}

    assert ids("has_team__exact=1") == {yes3.pk, yes5.pk}
    assert ids("has_team__exact=0") == {no.pk}
    assert ids("has_team__isnull=True") == {old.pk}
    assert ids("team_size=3") == {yes3.pk}


@override_settings(REQUIRE_2FA=False)
def test_supervisor_is_not_offered_the_team_filters_and_cannot_use_them_in_the_url(client):
    """has_team / team_size are not in supervisor_fields (decision for the lead): the
    supervisor's list shows status and counts only, and a lookup on those fields typed
    into the URL is refused like any other hidden field."""
    call_command("setup_roles", stdout=StringIO())
    user = User.objects.create_user("sup", password="x", is_staff=True)
    user.groups.add(Group.objects.get(name="supervisor"))
    client.force_login(user)
    make_ballot(1, has_team=True, team_size=3)

    page = client.get("/staff/voting/ballot/")
    assert page.status_code == 200
    text = page.content.decode()
    assert "has_team" not in text and "team_size" not in text
    assert "status__exact" in text  # control: an allowed filter is still offered

    for query in (
        "has_team__exact=1",
        "team_size=3",
        "team_size__exact=3",
        "has_team__isnull=True",
    ):
        assert client.get(f"/staff/voting/ballot/?{query}").status_code == 400


# ------------------------------------------------------- vote_report team lines


def report() -> str:
    out = StringIO()
    call_command("vote_report", stdout=out)
    return out.getvalue()


def test_vote_report_counts_the_team_question_over_counted_ballots_only():
    make_ballot(1, has_team=True, team_size=2)
    make_ballot(2, has_team=True, team_size=2)
    make_ballot(3, has_team=True, team_size=5)
    make_ballot(4, has_team=False)
    make_ballot(5, has_team=False)
    make_ballot(6, has_team=False)
    make_ballot(7)  # unanswered, cast before the question
    # none of these may show up: they are not counted ballots
    make_ballot(8, status="held", has_team=True, team_size=4, held_reason="datacenter")
    make_ballot(9, status="invalidated", has_team=False)

    lines = report().split("Team question (counted ballots):")[1].splitlines()
    block = "\n".join(lines[1:9])

    assert "  yes: 3" in block
    assert "    team of 2: 2" in block
    assert "    team of 3: 0" in block
    assert "    team of 4: 0" in block  # the held ballot with a team of 4 is not counted
    assert "    team of 5: 1" in block
    assert "  no: 3" in block
    assert "  unanswered: 1" in block


def test_vote_report_with_no_ballots_prints_zero_team_lines():
    text = report()
    assert "  yes: 0" in text and "  no: 0" in text and "  unanswered: 0" in text


def test_vote_report_lists_held_ballots_by_reason():
    make_ballot(1, status="held", held_reason="datacenter")
    make_ballot(2, status="held", held_reason="datacenter")
    make_ballot(3, status="held", held_reason="identity_counted")
    make_ballot(4, status="counted")

    block = report().split("Held ballots by reason:")[1].split("\n\n")[0]
    assert "  datacenter: 2" in block and "  identity_counted: 1" in block
