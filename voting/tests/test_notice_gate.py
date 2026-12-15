"""The vote collects data (voter cookie, hashed network and browser, ASN, ballots), so like
/register/ and /attend/ it stays closed while the privacy notice has [placeholders]
(privacy review 2026-12-15, finding 1). Tests marked real_privacy_notice see the real
strings; the others run as if the owner had filled them (conftest.py)."""

import pytest

from conftest import set_phase
from core.content import CONTENT
from core.phases import Phase
from voting.models import Ballot

pytestmark = pytest.mark.django_db


@pytest.mark.real_privacy_notice
def test_vote_get_is_a_closed_page_without_form_or_cookie(client, phase_vote, candidate_games):
    response = client.get("/vote/")
    body = response.content.decode()
    assert response.status_code == 200
    assert CONTENT["PHASE_SOON"] in body
    assert "<form" not in body and "csrfmiddlewaretoken" not in body
    assert not response.cookies  # no voter cookie is issued
    assert "no-store" in response["Cache-Control"]


@pytest.mark.real_privacy_notice
def test_vote_post_is_refused_and_stores_nothing(client, phase_vote, candidate_games):
    response = client.post("/vote/", {"choices": [g.pk for g in candidate_games[:3]]})
    assert response.status_code == 403
    assert CONTENT["PHASE_SOON"] in response.content.decode()
    assert not response.cookies
    assert not Ballot.objects.exists()


def test_vote_works_once_the_notice_is_complete(client, phase_vote, candidate_games):
    response = client.get("/vote/")
    assert "<form" in response.content.decode()
    assert response.cookies  # the voter cookie


@pytest.mark.real_privacy_notice
@pytest.mark.parametrize("phase", [Phase.PRE, Phase.PERMITS, Phase.REGISTRATION])
def test_results_pages_do_not_depend_on_the_notice(client, candidate_games, phase):
    """Totals expose nothing personal: after the vote closes they stay as they were."""
    set_phase(phase)
    assert client.get("/vote/results/").status_code == 200
    if phase != Phase.PRE:
        assert CONTENT["PHASE_SOON"] not in client.get("/vote/").content.decode()


@pytest.mark.real_privacy_notice
def test_home_has_no_vote_links_while_the_gate_keeps_the_vote_closed(
    client, phase_vote, candidate_games
):
    body = client.get("/").content.decode()
    assert 'href="/vote/' not in body


def test_home_links_to_the_vote_once_the_notice_is_complete(client, phase_vote, candidate_games):
    assert 'href="/vote/"' in client.get("/").content.decode()
