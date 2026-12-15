"""Security review 2026-12-15 (bracket): finding 1d (malformed match id) and finding 7
(a referee cannot finish a match that lacks a player, and a result never overwrites a
match that is already decided)."""

import pytest
from django.contrib.auth.models import Group, User
from django.core.exceptions import ValidationError
from django.core.management import call_command

from bracket import services
from bracket.draw import draw
from bracket.models import Match
from conftest import fill_confirmed
from core.content import CONTENT

pytestmark = pytest.mark.django_db


@pytest.fixture
def referee_client(client, game):
    call_command("setup_roles")
    user = User.objects.create_user("ref1", password="x", is_staff=True)
    user.groups.add(Group.objects.get(name="referee"))
    client.login(username="ref1", password="x")
    fill_confirmed(game, 16)
    draw(game, seed=1)
    return client


@pytest.fixture
def actor(db):
    return User.objects.create_user("actor", password="x", is_staff=True)


# --------------------------------------------------------------------------- 1d


@pytest.mark.parametrize("match_id", ["abc", "", "1.5", "-1", "9" * 5000, "١٢٣abc", "1 or 1"])
def test_malformed_match_id_shows_the_save_error_instead_of_a_500(referee_client, match_id):
    response = referee_client.post(
        "/staff/results/", {"match_id": match_id, "winner_id": "1"}, follow=True
    )
    assert response.status_code == 200
    assert CONTENT["STAFF_ERR_SAVE"] in response.content.decode()
    assert not Match.objects.filter(status=Match.Status.DONE).exists()


def test_well_formed_unknown_match_id_is_still_a_404(referee_client):
    assert referee_client.post("/staff/results/", {"match_id": "999999999"}).status_code == 404


# --------------------------------------------------------------------------- 7


def one_sided_match(game):
    """A round-2 match with only player1 known: its other feeder has not been played."""
    r1 = Match.objects.get(game=game, round=1, slot=1)
    nxt = r1.next_match
    nxt.player1 = r1.player1
    nxt.player2 = None
    nxt.save()
    return nxt


def test_referee_post_cannot_finish_a_match_with_one_player(referee_client, game):
    nxt = one_sided_match(game)
    response = referee_client.post(
        "/staff/results/",
        {"match_id": nxt.pk, "winner_id": nxt.player1_id, "score": "1-0"},
        follow=True,
    )
    nxt.refresh_from_db()
    assert nxt.status == Match.Status.PENDING and nxt.winner_id is None
    assert CONTENT["STAFF_ERR_SAVE"] in response.content.decode()


def test_enter_result_refuses_a_match_without_both_players(game, actor):
    fill_confirmed(game, 16)
    draw(game, seed=1)
    nxt = one_sided_match(game)
    with pytest.raises(ValidationError):
        services.enter_result(nxt, nxt.player1, "1-0", actor)
    assert not Match.objects.get(pk=nxt.pk).winner_id


def test_later_feeder_cannot_overwrite_a_match_that_was_decided(game, actor):
    """The attack's second half: the other feeder's winner used to be written into the
    already-finished match."""
    fill_confirmed(game, 16)
    draw(game, seed=1)
    a = Match.objects.get(game=game, round=1, slot=1)
    nxt = a.next_match
    # `nxt` is decided already (as the hand-made POST would have left it)...
    nxt.player1, nxt.player2 = a.player1, a.player2
    nxt.winner, nxt.status = a.player1, Match.Status.DONE
    nxt.save()
    # ...so a result from its feeder must not touch it.
    with pytest.raises(ValidationError):
        services.enter_result(a, a.player2, "2-1", actor)
    nxt.refresh_from_db()
    assert (nxt.player1_id, nxt.player2_id, nxt.winner_id) == (
        a.player1_id,
        a.player2_id,
        a.player1_id,
    )
    a.refresh_from_db()
    assert a.status == Match.Status.PENDING  # the whole transaction rolled back


def test_normal_play_through_still_works(game, actor):
    fill_confirmed(game, 16)
    draw(game, seed=1)
    for slot in (1, 2):
        m = Match.objects.get(game=game, round=1, slot=slot)
        services.enter_result(m, m.player1, "1-0", actor)
    nxt = Match.objects.get(game=game, round=2, slot=1)
    assert nxt.player1_id and nxt.player2_id
    services.enter_result(nxt, nxt.player2, "2-0", actor)
    assert Match.objects.get(pk=nxt.pk).status == Match.Status.DONE
