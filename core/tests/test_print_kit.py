"""Printed event-day fallback (/staff/print/..., docs/operations.md → Event days).

docs/plan.md G3 needs "printed bracket + player + VIP lists" before day 1, and "the printed
event-day fallback" is on the never-cut list. Three staff pages:

  /staff/print/bracket/  referee + admin   public data only (gamer tags), not phase-gated
  /staff/print/players/  admin only        names + phones: audit-logged on every view
  /staff/print/vips/     admin only        names + organisations, no contact details: audited
"""

from io import StringIO

import pytest
from django.conf import settings
from django.contrib.auth.models import Group, Permission, User
from django.core.management import call_command
from django.test import override_settings

from bracket import services
from bracket.draw import draw
from bracket.models import Match
from conftest import fill_confirmed, make_player, set_phase
from core.content import CONTENT
from core.models import AuditLog, Game
from core.phases import Phase
from invitations.models import Invitation
from registration.models import Registration

pytestmark = pytest.mark.django_db

BRACKET, PLAYERS, VIPS = "/staff/print/bracket/", "/staff/print/players/", "/staff/print/vips/"
ALL_PAGES = [BRACKET, PLAYERS, VIPS]


@pytest.fixture
def roles():
    call_command("setup_roles", stdout=StringIO())


def login_as(client, role):
    user = User.objects.create_user(f"{role}1", password="x", is_staff=True)
    user.groups.add(Group.objects.get(name=role))
    client.force_login(user)
    return user


def login_admin(client):
    user = User.objects.create_superuser("boss", password="x")
    client.force_login(user)
    return user


def verify_second_factor(client, user):
    """What django_otp.login() stores after a correct TOTP code."""
    from django_otp.plugins.otp_totp.models import TOTPDevice

    device = TOTPDevice.objects.create(user=user, name="default", confirmed=True)
    session = client.session
    session["otp_device_id"] = device.persistent_id
    session.save()


# ------------------------------------------------------------------ permissions


@pytest.mark.parametrize("url", ALL_PAGES)
def test_anonymous_is_refused(client, url):
    # Same gate as /staff/results/ and /staff/checkin/ (core/staff.py): no page, but a
    # redirect to the staff login that comes back here (QA fixes 2026-12-07).
    response = client.get(url)
    assert response.status_code == 302
    assert response["Location"].startswith(settings.LOGIN_URL)
    assert "next=" in response["Location"]


@pytest.mark.parametrize("url", ALL_PAGES)
def test_door_staff_cannot_open_any_print_page(client, roles, url):
    login_as(client, "door")
    assert client.get(url).status_code == 403


def test_referee_prints_the_bracket_but_not_the_personal_data_lists(client, roles):
    login_as(client, "referee")
    assert client.get(BRACKET).status_code == 200
    assert client.get(PLAYERS).status_code == 403
    assert client.get(VIPS).status_code == 403


def test_lists_are_superuser_only_even_with_the_model_permissions(client):
    """Defence in depth, like the Invitation admin: a staff group given view_player /
    view_invitation by mistake still cannot print the lists."""
    user = User.objects.create_user("helper", password="x", is_staff=True)
    user.user_permissions.set(
        Permission.objects.filter(codename__in=["view_player", "view_invitation"])
    )
    client.force_login(user)
    assert client.get(PLAYERS).status_code == 403
    assert client.get(VIPS).status_code == 403
    assert not AuditLog.objects.exists()  # a refused request is not a print


@pytest.mark.parametrize("url", ALL_PAGES)
def test_admin_can_open_every_print_page(client, url):
    login_admin(client)
    assert client.get(url).status_code == 200


@override_settings(REQUIRE_2FA=True)
@pytest.mark.parametrize("who,url", [("referee", BRACKET), ("admin", PLAYERS), ("admin", VIPS)])
def test_print_pages_require_a_verified_second_factor(client, roles, who, url):
    user = login_admin(client) if who == "admin" else login_as(client, who)
    assert client.get(url).status_code == 403  # password-only session
    verify_second_factor(client, user)
    assert client.get(url).status_code == 200


@pytest.mark.parametrize("url", ALL_PAGES)
def test_print_pages_are_never_cached(client, url):
    login_admin(client)
    assert "no-store" in client.get(url)["Cache-Control"]


# ------------------------------------------------------------------ bracket sheets


@pytest.fixture
def two_games(game):
    """`game` with a draw and one result entered; a second game with no draw yet."""
    other = Game.objects.create(
        slug="fifa", name_ar="فيفا", name_en="FIFA", status=Game.Status.CONFIRMED, display_order=1
    )
    fill_confirmed(game, 16)
    draw(game, seed=1)
    first = Match.objects.get(game=game, round=1, slot=1)
    services.enter_result(first, first.player2, "3–1", actor=None)
    return game, other, first


def _sheets(body: str) -> list[str]:
    return body.split('<section class="print-sheet')[1:]


def test_bracket_sheet_is_not_phase_gated(client, roles, two_games):
    game, _, first = two_games
    set_phase(Phase.PRE)  # before the event: the public bracket still says "soon"
    public = client.get(f"/bracket/{game.slug}/").content.decode()
    assert first.player1.game_player_id not in public

    login_as(client, "referee")
    sheet = client.get(BRACKET).content.decode()
    assert first.player1.game_player_id in sheet


def test_one_sheet_per_game_with_the_public_match_numbers(client, roles, two_games):
    game, other, _ = two_games
    login_as(client, "referee")
    body = client.get(BRACKET).content.decode()
    sheets = _sheets(body)
    assert len(sheets) == 2  # one page per confirmed game, in display order
    assert game.name_ar in sheets[0] and other.name_ar in sheets[1]
    # Drawn game: all 15 matches, numbered م1–م15 exactly as on the public tree.
    assert sheets[0].count('data-match="') == 15
    for n in range(1, 16):
        assert CONTENT["MATCH_NO"].replace("{n}", str(n)) in sheets[0]
    assert CONTENT["FINAL_MATCH"] in sheets[0]
    # Game without a draw: says so instead of an empty tree.
    assert CONTENT["PRINT_NO_DRAW"] in sheets[1] and "print-cell" not in sheets[1]


def test_results_in_are_printed_and_open_slots_are_blank_lines(client, roles, two_games):
    game, _, first = two_games
    login_as(client, "referee")
    sheet = _sheets(client.get(BRACKET).content.decode())[0]
    winner, loser = first.player2.game_player_id, first.player1.game_player_id

    m1 = sheet.split('data-match="1-1"', 1)[1].split('data-match="', 1)[0]
    assert "3–1" in m1  # the score
    assert f'class="print-p win"><bdi dir="auto">{winner}</bdi>' in m1  # winner marked
    assert f'class="print-p"><bdi dir="auto">{loser}</bdi>' in m1

    qf1 = sheet.split('data-match="2-1"', 1)[1].split('data-match="', 1)[0]
    assert winner in qf1  # the winner already moved on (services.enter_result)
    assert CONTENT["WINNER_OF"].replace("{n}", "2") in qf1  # other slot: a line to write on


def test_bracket_sheet_shows_gamer_tags_only(client, roles, two_games):
    game, _, first = two_games
    login_as(client, "referee")
    body = client.get(BRACKET).content.decode()
    assert first.player1.player.full_name not in body  # "Player 10xx"
    assert "+9665" not in body  # no phone numbers
    assert not AuditLog.objects.filter(action__startswith="print.").exists()  # public data


def test_game_filter_prints_one_game(client, roles, two_games):
    game, other, _ = two_games
    login_as(client, "referee")
    sheets = _sheets(client.get(BRACKET, {"game": other.slug}).content.decode())
    assert len(sheets) == 1 and other.name_ar in sheets[0]
    assert client.get(BRACKET, {"game": "no-such-game"}).status_code == 404


# ------------------------------------------------------------------ player list


def test_player_list_has_confirmed_players_with_phones_one_page_per_game(client, game):
    confirmed = fill_confirmed(game, 3)
    waiting = Registration.objects.create(
        player=make_player(1), game=game, status=Registration.Status.WAITLISTED,
        waitlist_position=1, game_player_id="waiting-tag",
    )  # fmt: skip
    gone = [
        Registration.objects.create(
            player=make_player(2 + i), game=game, status=status, game_player_id=f"gone-{i}"
        )
        for i, status in enumerate([Registration.Status.WITHDRAWN, Registration.Status.REMOVED])
    ]
    Game.objects.create(slug="fifa", name_ar="فيفا", status=Game.Status.CONFIRMED)
    login_admin(client)
    body = client.get(PLAYERS).content.decode()
    sheets = _sheets(body)
    assert len(sheets) == 2
    for r in confirmed:
        assert r.player.full_name in sheets[0]
        assert r.player.phone in sheets[0]
        assert r.game_player_id in sheets[0]
    for r in [waiting, *gone]:  # only CONFIRMED seats are printed
        assert r.game_player_id not in body and r.player.phone not in body
    assert CONTENT["PRINT_CONTROLLED"] in sheets[0]
    assert CONTENT["STAFF_NO_RESULTS"] in sheets[1]  # a game with nobody confirmed


def test_every_view_of_the_player_list_is_audit_logged(client, game):
    fill_confirmed(game, 3)
    admin = login_admin(client)
    client.get(PLAYERS)
    client.get(PLAYERS)
    logs = AuditLog.objects.filter(action="print.players")
    assert logs.count() == 2
    log = logs.first()
    assert log.actor == admin
    assert log.model == "registration.Registration" and log.object_id == "count=3"


# ------------------------------------------------------------------ VIP list


def test_vip_list_shows_only_valid_guests_and_no_contact_details(client):
    def guest(name, status):
        return Invitation.objects.create(
            guest_name=name, organization="الاتحاد", contact_email=f"{name}@example.com",
            contact_phone="0551230000", status=status,
        )  # fmt: skip

    guest("sent-guest", Invitation.Status.SENT)
    guest("arrived-guest", Invitation.Status.CHECKED_IN)
    guest("unsent-guest", Invitation.Status.CREATED)
    guest("revoked-guest", Invitation.Status.REVOKED)
    login_admin(client)
    body = client.get(VIPS).content.decode()
    assert "sent-guest" in body and "arrived-guest" in body and "الاتحاد" in body
    assert "unsent-guest" not in body and "revoked-guest" not in body
    assert "@example.com" not in body and "0551230000" not in body  # handed to the door
    assert CONTENT["PRINT_CONTROLLED"] in body


def test_every_view_of_the_vip_list_is_audit_logged(client):
    Invitation.objects.create(guest_name="g", status=Invitation.Status.SENT)
    admin = login_admin(client)
    client.get(VIPS)
    log = AuditLog.objects.get(action="print.vips")
    assert log.actor == admin
    assert log.model == "invitations.Invitation" and log.object_id == "count=1"


# ------------------------------------------------------------------ print stylesheet


def _css() -> str:
    from pathlib import Path

    from django.conf import settings

    return Path(settings.BASE_DIR, "static", "css", "base.css").read_text(encoding="utf-8")


def test_print_css_uses_a4_without_browser_headers_and_a_page_per_game():
    """@page margin 0 makes browsers drop their header/footer (page URL + title);
    the named page keeps that for the landscape bracket sheets."""
    css = _css()
    named = css.split("@page bracket-sheet", 1)[1].split("}", 1)[0]
    assert "size: A4 landscape" in named
    assert "margin: 0" in named
    print_kit = css.split("Staff print sheets", 1)[1]
    assert ".print-landscape { page: bracket-sheet; }" in print_kit
    assert ".print-sheet { page: list-sheet; break-after: page; }" in print_kit  # 1 game/page
    lists = css.split("@page list-sheet", 1)[1].split("}", 1)[0]
    assert "size: A4 portrait" in lists and "margin: 0" in lists
    # a list longer than one page keeps its white border on page 2 (review 2026-12-07)
    assert "box-decoration-break: clone" in print_kit


def test_print_pages_never_print_the_staff_bar_or_hint(client):
    """The staff bar (username + logout) and the on-screen hint stay off the paper."""
    css = _css()
    # The badge print block (shared by every page) hides the header bar on paper.
    assert ".badge-print, .funnel-head, .footer { display: none !important; }" in css
    print_kit_print = css.split("Staff print sheets", 1)[1].split("@media print", 1)[1]
    assert ".print-hint, .print-tabs { display: none !important; }" in print_kit_print
    login_admin(client)
    body = client.get(BRACKET).content.decode()
    assert 'class="print-hint"' in body and "funnel-head staff-head" in body
