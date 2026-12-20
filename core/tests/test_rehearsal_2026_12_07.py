"""Regression tests for the 2026-12-07 browser dress rehearsal (each test names the finding).

1. badge name was white on the white card
2. expired CSRF showed Django's English 403 page
3. permission denial said "temporary error" with no way back
4. home kept the "register" CTA after registration closed
5. wrong number of vote ticks: generic error and the ticks were cleared
6. invalid phone showed the generic error instead of a phone message
7. byes were labelled as a withdrawal
8. waitlisted manage page: green tick
9. phone input attributes
10. vote page showed the Turnstile widget while Turnstile was off
11. manage link copy button
"""

import re
from io import StringIO
from pathlib import Path

import pytest
from django.contrib.auth.models import Group, User
from django.core.management import call_command
from django.test import Client, override_settings

from bracket import tree
from bracket.draw import draw
from conftest import fill_confirmed, set_phase
from core.content import CONTENT
from core.phases import Phase
from registration import services
from registration.models import Registration

pytestmark = pytest.mark.django_db

CSS = Path(__file__).resolve().parents[2] / "static" / "css" / "base.css"
MAIN_JS = Path(__file__).resolve().parents[2] / "static" / "js" / "main.js"


def _register(game, i=1):
    set_phase(Phase.REGISTRATION)
    return services.register(
        full_name=f"لاعب {i}",
        phone=f"+96655123456{i}",
        email="",
        game=game,
        game_player_id=f"tag-{i}",
    )


# ---------------------------------------------------------------- finding 1


def test_badge_name_has_its_own_dark_colour():
    """The global `h1 { color: #FFFFFF }` would otherwise win on the white card."""
    css = CSS.read_text()
    rule = re.search(r"\.badge-name\s*\{([^}]*)\}", css).group(1)
    assert re.search(r"color:\s*#0B1220", rule)


# ---------------------------------------------------------------- finding 2


def test_csrf_failure_is_the_arabic_page_with_403_and_no_store(game, phase_registration):
    strict = Client(enforce_csrf_checks=True)
    response = strict.post(f"/register/{game.slug}/", {"full_name": "x"})
    assert response.status_code == 403
    body = response.content.decode()
    assert CONTENT["ERR_CSRF"] in body
    assert "CSRF verification failed" not in body  # Django's English page
    assert f'href="/register/{game.slug}/"' in body  # way back to the form
    assert "no-store" in response.headers["Cache-Control"]


def test_csrf_failure_on_vote_and_staff_pages_is_arabic(phase_vote):
    strict = Client(enforce_csrf_checks=True)
    for url in ("/vote/", "/staff/checkin/"):
        response = strict.post(url, {})
        assert response.status_code == 403
        assert CONTENT["ERR_CSRF"] in response.content.decode()


# ---------------------------------------------------------------- finding 3


@pytest.fixture
def roles():
    call_command("setup_roles", stdout=StringIO())


def test_permission_denied_says_so_and_links_back_to_staff(client, roles):
    user = User.objects.create_user("door1", password="x", is_staff=True)
    user.groups.add(Group.objects.get(name="door"))
    client.force_login(user)
    response = client.get("/staff/results/")
    assert response.status_code == 403
    body = response.content.decode()
    assert CONTENT["ERR_403"] in body
    assert CONTENT["ERR_RETRY"] not in body  # not a "temporary error"
    assert 'href="/staff/"' in body and CONTENT["ERR_BACK_STAFF"] in body


def test_403_page_for_a_public_path_links_home():
    from django.test import RequestFactory

    from core.views import error_403

    request = RequestFactory().get("/somewhere/")
    request.user = None
    body = error_403(request).content.decode()
    assert CONTENT["ERR_403"] in body
    assert 'href="/"' in body and 'href="/staff/"' not in body


# ---------------------------------------------------------------- finding 4


@pytest.mark.parametrize("phase", [Phase.EVENT, Phase.ARCHIVE])
def test_home_ctas_point_to_the_bracket_after_registration_closes(client, phase):
    set_phase(phase)
    body = client.get("/").content.decode()
    assert 'class="cta" href="/bracket/"' in body
    assert 'href="#join"' not in body  # no CTA leads to the "coming soon" panel any more
    assert 'id="join"' not in body
    assert "REGISTER NOW" not in body  # the decorative hero rail
    assert "Set-Cookie" not in client.get("/").headers  # still no per-visitor state


def test_home_registration_phase_still_offers_registration(client):
    set_phase(Phase.REGISTRATION)
    body = client.get("/").content.decode()
    assert 'class="cta" href="/register/"' in body
    assert 'id="join"' in body
    assert "REGISTER NOW" in body


# ---------------------------------------------------------------- finding 5 + 10


def _tick(candidate_games, n):
    return [g.pk for g in candidate_games[:n]]


# Valid voter details (vote definition 2026-12-16: name, phone, email, consent).
VOTER = {
    "full_name": "زائر الاختبار",
    "phone": "0512345699",
    "email": "rehearsal-voter@example.com",
    "consent": "on",
    "has_team": "no",  # the team question (2026-12-16) is required on every ballot
}


@pytest.mark.parametrize("n", [0, 2])
def test_wrong_number_of_ticks_names_the_count_and_keeps_the_ticks(
    client, phase_vote, candidate_games, n
):
    client.get("/vote/")  # gets the voter cookie
    response = client.post("/vote/", {"choices": _tick(candidate_games, n), **VOTER})
    assert response.status_code == 400
    body = response.content.decode()
    # VOTE_INSTR (which says to pick one game) is repeated inside the error box.
    assert body.count(CONTENT["VOTE_INSTR"]) == 2  # once in the header, once as the error
    assert CONTENT["ERR_RETRY"] not in body
    # The visitor's ticks survive (count game inputs only — consent also renders "checked").
    assert len(re.findall(r'name="choices"[^>]* checked', body)) == n


def test_vote_without_cookie_keeps_the_ticks_too(client, phase_vote, candidate_games):
    response = client.post("/vote/", {"choices": _tick(candidate_games, 1), **VOTER})
    assert response.status_code == 400
    body = response.content.decode()
    assert CONTENT["ERR_RETRY"] in body
    assert len(re.findall(r'name="choices"[^>]* checked', body)) == 1
    assert VOTER["full_name"] in body  # the typed details survive too


@override_settings(TURNSTILE_ENABLED=False, TURNSTILE_SITE_KEY="1x00000000000000000000AA")
def test_vote_page_has_no_turnstile_widget_when_turnstile_is_off(client, phase_vote):
    client.get("/vote/")
    for response in (client.get("/vote/"), client.post("/vote/", {})):
        assert "cf-turnstile" not in response.content.decode()


@override_settings(TURNSTILE_ENABLED=True, TURNSTILE_SITE_KEY="1x00000000000000000000AA")
def test_vote_page_shows_turnstile_when_enabled(client, phase_vote):
    assert "cf-turnstile" in client.get("/vote/").content.decode()


# ---------------------------------------------------------------- finding 6 + 9


@pytest.mark.parametrize("bad", ["12", "05abcdefgh", "+4412345678"])
def test_invalid_phone_gets_the_phone_message_on_the_phone_field(
    client, game, phase_registration, bad
):
    response = client.post(
        f"/register/{game.slug}/",
        {"full_name": "لاعب", "phone": bad, "game_player_id": "t", "consent": "on"},
    )
    form = response.context["form"]
    assert form.errors["phone"] == [CONTENT["ERR_PHONE_INVALID"]]
    body = response.content.decode()
    assert CONTENT["ERR_RETRY"] not in body
    # the message sits UNDER the phone input (inside its own field block), not above its label
    assert body.index('name="phone"') < body.index(CONTENT["ERR_PHONE_INVALID"])
    assert body.index(CONTENT["ERR_PHONE_INVALID"]) < body.index('name="email"')


def test_phone_input_attributes(client, game, phase_registration):
    body = client.get(f"/register/{game.slug}/").content.decode()
    tag = re.search(r'<input[^>]*name="phone"[^>]*>', body).group(0)
    for attr in ('inputmode="tel"', 'dir="ltr"', 'autocomplete="tel"', 'type="tel"'):
        assert attr in tag


# ---------------------------------------------------------------- finding 7


def test_byes_are_labelled_as_byes_not_withdrawals(client, game, phase_registration):
    fill_confirmed(game, 5)
    draw(game, seed=3)
    set_phase(Phase.EVENT)
    cells = [c for col in tree.build(list(game.matches.all())) for g in col.groups for c in g]
    byes = [c for c in cells if c.bye]
    assert byes and all(c.match.status == "forfeit" for c in byes if c.match.round == 1)
    body = client.get(f"/bracket/{game.slug}/").content.decode()
    assert CONTENT["MATCH_BYE"] in body
    assert f">{CONTENT['MATCH_FORFEIT']}<" not in body  # no real forfeit exists here
    assert f'data-bye="{CONTENT["MATCH_BYE"]}"' in body  # live script's label


def test_a_real_forfeit_between_two_players_keeps_the_forfeit_label(client, game):
    fill_confirmed(game, 16)
    draw(game, seed=1)
    match = game.matches.get(round=1, slot=1)
    assert match.player1_id and match.player2_id
    match.status, match.winner = "forfeit", match.player1
    match.save()
    cell = next(
        c
        for col in tree.build(list(game.matches.all()))
        for g in col.groups
        for c in g
        if c.match.pk == match.pk
    )
    assert not cell.bye
    set_phase(Phase.EVENT)
    body = client.get(f"/bracket/{game.slug}/").content.decode()
    assert f">{CONTENT['MATCH_FORFEIT']}<" in body


def test_print_sheet_labels_byes(client, game, roles):
    fill_confirmed(game, 5)
    draw(game, seed=3)
    set_phase(Phase.EVENT)
    admin = User.objects.create_superuser("boss", password="x")
    client.force_login(admin)
    body = client.get("/staff/print/bracket/").content.decode()
    assert CONTENT["MATCH_BYE"] in body


# ---------------------------------------------------------------- finding 8 + 11


def test_waitlisted_manage_page_has_a_clock_not_a_tick(client, game):
    fill_confirmed(game, 1)
    game.seats = 1
    game.save()
    registration, token = _register(game, 2)
    assert registration.status == Registration.Status.WAITLISTED
    body = client.get(f"/r/{token}/").content.decode()
    assert "m8 12 3 3 5-6" not in body  # the tick (accent-coloured confirmation icon)
    assert "M12 7v5l3 2" in body  # clock hands
    assert "flex-shrink: 0" in CSS.read_text()  # .status-icon cannot be squeezed


def test_confirmed_manage_page_keeps_the_tick(client, game):
    registration, token = _register(game)
    assert registration.status == Registration.Status.CONFIRMED
    body = client.get(f"/r/{token}/").content.decode()
    assert "m8 12 3 3 5-6" in body  # the tick
    assert "M12 7v5l3 2" not in body  # not the clock


def test_new_manage_page_has_a_copy_button_that_needs_javascript(client, game):
    registration, token = _register(game)
    body = client.get(f"/r/{token}/?new=1").content.decode()
    assert 'data-copy="#manage-link"' in body and 'id="manage-link"' in body
    assert CONTENT["REG_COPY_LINK"] in body
    assert f'data-copied="{CONTENT["REG_LINK_COPIED"]}"' in body
    button = re.search(r"<button[^>]*data-copy[^>]*>", body).group(0)
    assert " hidden" in button  # no dead button without JS
    assert "onclick" not in body
    assert "data-copy" in MAIN_JS.read_text()
    # an old visit (no ?new=1) does not show the link, so no button either
    assert "data-copy" not in client.get(f"/r/{token}/").content.decode()


def test_csrf_retry_link_keeps_the_query_and_never_points_at_post_only_logout():
    strict = Client(enforce_csrf_checks=True)
    login = strict.post("/staff/login/?next=/staff/results/", {})
    assert 'href="/staff/login/?next=/staff/results/"' in login.content.decode()
    logout = strict.post("/staff/logout/", {})
    assert logout.status_code == 403
    assert 'href="/staff/"' in logout.content.decode()
