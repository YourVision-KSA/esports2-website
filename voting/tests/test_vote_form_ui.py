"""Server-rendered hooks of the vote page that main.js relies on (review 2026-12-16, A6).

The browser behaviour itself (focus lands on the grid, the size select becomes required)
is checked in a real browser, not here; these tests pin the HTML it depends on."""

import re

import pytest

from conftest import set_phase
from core.content import CONTENT
from core.phases import Phase

pytestmark = pytest.mark.django_db


def _get(client):
    set_phase(Phase.VOTE)
    return client.get("/vote/")


def test_team_question_legend_has_no_stray_colon(client, candidate_games):
    """«هل لديك فريق؟» already ends with a question mark; the form's label suffix made it
    «؟:». Only this legend loses the suffix; the other labels keep theirs."""
    html = _get(client).content.decode()
    assert "؟:" not in html
    legend = re.search(r"<legend>(.*?)</legend>", html, re.S).group(1)
    assert legend == CONTENT["VOTE_TEAM_Q"]
    assert legend.endswith("؟")
    # The other labels still carry their suffix (Django adds none after punctuation).
    assert re.search(r"<label[^>]*for=\"id_full_name\">[^<]*:</label>", html)


def test_team_size_select_ships_without_required(client, candidate_games):
    """Hidden until «نعم» is chosen; main.js adds required then. Shipping it required would
    block the submit for «لا» and for no JavaScript (the server enforces the rule)."""
    html = _get(client).content.decode()
    select = re.search(r"<select[^>]*name=\"team_size\"[^>]*>", html).group(0)
    assert "required" not in select
    assert "aria-required" not in select


def test_no_game_error_points_focus_at_the_game_grid(client, candidate_games):
    """POST with no game: the VOTE_COUNT alert carries data-focus-target naming the grid,
    and the grid exists under that id as a labelled radio group."""
    set_phase(Phase.VOTE)
    client.get("/vote/")  # voter cookie, so the error is VOTE_COUNT and not the retry
    response = client.post("/vote/", {})
    assert response.status_code == 400
    html = response.content.decode()
    alert = re.search(r"<p class=\"error\"[^>]*>", html).group(0)
    assert 'data-focus-target="vote-grid"' in alert
    grid = re.search(r"<div class=\"vote-grid\"[^>]*>", html).group(0)
    assert 'id="vote-grid"' in grid
    assert 'role="radiogroup"' in grid
    assert 'aria-invalid="true"' in grid
    # The group is named by the instruction line, which exists under that id.
    assert 'aria-labelledby="vote-instr"' in grid
    assert re.search(r"<p id=\"vote-instr\"[^>]*>" + CONTENT["VOTE_INSTR"], html)


def test_fresh_page_grid_is_not_marked_invalid(client, candidate_games):
    html = _get(client).content.decode()
    assert "data-focus-target" not in html
    assert "aria-invalid" not in re.search(r"<div class=\"vote-grid\"[^>]*>", html).group(0)


def test_retry_error_does_not_point_at_the_grid(client, candidate_games):
    """A game was picked but the browser had no voter cookie: ERR_RETRY, whose behaviour
    (scroll to the alert) must not change."""
    set_phase(Phase.VOTE)
    response = client.post("/vote/", {"choices": [candidate_games[0].pk]})
    assert response.status_code == 400
    html = response.content.decode()
    assert CONTENT["ERR_RETRY"] in html
    assert "data-focus-target" not in html
    assert "aria-invalid" not in re.search(r"<div class=\"vote-grid\"[^>]*>", html).group(0)
