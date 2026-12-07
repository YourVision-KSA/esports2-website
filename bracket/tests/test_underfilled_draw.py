"""Under-filled brackets (2..16 players): the bracket must always be able to finish.

With fewer than 8 players some round-of-16 matches have no players at all ("void").
A match whose other side is void is a bye: its only live player wins it by forfeit as
soon as they are known. docs/data-model.md → Match (bracket) → Draw."""

import pytest
from django.contrib.auth.models import User

from bracket import services, tree, views
from bracket.draw import draw
from bracket.models import Match
from conftest import fill_confirmed
from core.models import AuditLog

pytestmark = pytest.mark.django_db


def _play_everything(game, actor):
    """Enter a result for every playable match through the real service, the way referees
    do. Alternates player1 / player2 so both sides of the tree get exercised. Returns the
    number of results entered."""
    entered = 0
    while True:
        # What the staff results page offers: pending with both players known.
        playable = [m for m in views._pending() if m.game_id == game.pk]
        if not playable:
            return entered
        match = playable[0]
        winner = match.player1 if entered % 2 == 0 else match.player2
        services.enter_result(match, winner, "1–0", actor=actor)
        entered += 1


@pytest.fixture
def actor(db):
    return User.objects.create_user("ref1", password="x", is_staff=True)


@pytest.mark.parametrize("n", range(2, 17))
def test_bracket_always_reaches_a_champion(game, actor, n):
    fill_confirmed(game, n)
    draw(game, seed=n)
    entered = _play_everything(game, actor)

    matches = list(game.matches.all())
    void = services.void_match_ids(matches)
    final = next(m for m in matches if m.round == 4)
    assert final.winner_id is not None  # a champion, always
    assert final.winner_id in {r.pk for r in game.registrations.all()}
    # Every match is settled, except void ones, which never have players.
    for m in matches:
        if m.pk in void:
            assert (m.player1_id, m.player2_id, m.winner_id) == (None, None, None)
            assert m.status == Match.Status.PENDING
        else:
            assert m.status in (Match.Status.DONE, Match.Status.FORFEIT)
    # Single elimination: every player but the champion loses exactly one real match.
    assert entered == n - 1


@pytest.mark.parametrize("n", range(2, 17))
def test_staff_results_never_lists_an_unplayable_match(game, actor, n):
    fill_confirmed(game, n)
    draw(game, seed=n)
    while True:
        listed = views._pending()
        assert all(m.player1_id and m.player2_id for m in listed)
        if not listed:
            break
        services.enter_result(listed[0], listed[0].player1, "", actor=actor)


@pytest.mark.parametrize("n", [0, 1])
def test_draw_refuses_fewer_than_two_players(game, n):
    fill_confirmed(game, n)
    with pytest.raises(ValueError, match="need 2"):
        draw(game, seed=1)
    assert not game.matches.exists()  # nothing half-built
    assert not AuditLog.objects.filter(action="bracket.draw").exists()


def test_four_players_play_semi_finals_then_a_real_final(game):
    fill_confirmed(game, 4)
    draw(game, seed=1)
    final = game.matches.get(round=4)
    assert (final.player1_id, final.player2_id) == (None, None)  # not decided by a bye
    semis = game.matches.filter(round=3)
    assert all(m.player1_id and m.player2_id and m.status == Match.Status.PENDING for m in semis)


def test_two_players_meet_in_the_final(game):
    a, b = fill_confirmed(game, 2)
    draw(game, seed=1)
    final = game.matches.get(round=4)
    assert {final.player1_id, final.player2_id} == {a.pk, b.pk}
    assert final.status == Match.Status.PENDING


def test_void_match_is_marked_on_the_public_page(client, game, phase_event):
    fill_confirmed(game, 3)
    draw(game, seed=1)
    columns = tree.build(list(game.matches.all()))
    cells = {c.key: c for col in columns for g in col.groups for c in g}
    assert cells["1-2"].void and not cells["1-1"].void
    assert cells["4-1"].void is False
    # a side fed by an empty match says "nothing", not «winner of M»
    assert cells["2-1"].placeholder2 == "—"
    body = client.get(f"/bracket/{game.slug}/").content.decode()
    assert body.count('data-void="1"') == len([c for c in cells.values() if c.void])
    # the live-update API still lists all 15 matches (the page layout needs them)
    assert len(client.get(f"/api/bracket/{game.slug}.json").json()["matches"]) == 15


def test_correction_with_pending_downstream_still_works(game, actor, admin_user):
    fill_confirmed(game, 3)
    draw(game, seed=2)
    semi = game.matches.get(round=3, slot=1)  # the only real match before the final
    services.enter_result(semi, semi.player1, "2–1", actor=actor)
    services.correct_result(semi, semi.player2, "1–2", actor=admin_user)
    final = game.matches.get(round=4)
    assert final.player1_id == semi.player2_id


def test_correction_looks_past_byes_to_the_next_real_match(game, actor, admin_user):
    a, b = fill_confirmed(game, 2)
    draw(game, seed=1)
    r16 = game.matches.get(round=1, slot=1)  # lone player: bye, then byes up to the final
    assert r16.status == Match.Status.FORFEIT
    final = game.matches.get(round=4)
    assert services._first_played_downstream(r16) == final
    # final not played yet: allowed (same lone player, so nothing changes)
    services.correct_result(r16, r16.winner, "", actor=admin_user)
    services.enter_result(final, final.player1, "1–0", actor=actor)
    with pytest.raises(services.CorrectionBlocked):
        services.correct_result(r16, r16.winner, "", actor=admin_user)
    assert AuditLog.objects.filter(action="result.correct_blocked").exists()


def test_propagate_resolves_a_chain_of_byes_and_reports_it(game):
    fill_confirmed(game, 2)
    draw(game, seed=1)
    r16 = game.matches.get(round=1, slot=1)
    # Rewind the byes above it, then push the player up again as a result would.
    game.matches.filter(round__in=(2, 3)).update(player1=None, winner=None, status="pending")
    game.matches.filter(round=2).update(player2=None)
    resolved = services._propagate(r16, r16.winner)
    qf, sf = game.matches.get(round=2, slot=1), game.matches.get(round=3, slot=1)
    assert resolved == [qf.pk, sf.pk]
    assert (qf.status, sf.status) == (Match.Status.FORFEIT, Match.Status.FORFEIT)
    assert qf.winner_id == sf.winner_id == r16.winner_id
    assert game.matches.get(round=4).player1_id == r16.winner_id
