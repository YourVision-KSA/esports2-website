"""Regression tests for the 2026-12-07 QA audit (each test names the finding).

1. English Django validation messages on the Arabic registration form
2. anonymous staff hit a dead-end 403 instead of the login page
3. a phase-gated POST outside its window returned bare English "closed"
6. content placeholders ({n}, {game}…) rendered at the end of the sentence
7. English registration status inside the Arabic manage-link email
"""

import re

import pytest
from django.contrib.auth.models import User
from django.template import Context, Template

from conftest import fill_confirmed, set_phase
from core.content import CONTENT
from core.models import OutboxEmail
from core.phases import Phase
from registration import services

pytestmark = pytest.mark.django_db

# Phrases Django would show if USE_I18N-less defaults leaked through.
ENGLISH_DEFAULTS = [
    "This field is required",
    "Ensure this value has at most",
    "Enter a valid email address",
    "Null characters are not allowed",
    "Enter a valid value",
]


def _no_english(text):
    for phrase in ENGLISH_DEFAULTS:
        assert phrase not in text, phrase


VALID = {
    "full_name": "لاعب",
    "phone": "0551234567",
    "email": "",
    "game_player_id": "tag",
    "consent": "on",
}


# ---------------------------------------------------------------- finding 1


def test_empty_registration_form_errors_are_arabic(client, game, phase_registration):
    body = client.post(f"/register/{game.slug}/", {}).content.decode()
    _no_english(body)
    assert CONTENT["ERR_REQUIRED"] in body
    assert CONTENT["ERR_CONSENT_REQUIRED"] in body


def test_too_long_name_error_is_arabic(client, game, phase_registration):
    body = client.post(
        f"/register/{game.slug}/", {**VALID, "full_name": "ا" * 121}
    ).content.decode()
    _no_english(body)
    assert CONTENT["ERR_MAX_LENGTH"].replace("{max}", "120") in body


def test_bad_email_error_is_arabic(client, game, phase_registration):
    body = client.post(
        f"/register/{game.slug}/", {**VALID, "email": "not-an-email"}
    ).content.decode()
    _no_english(body)
    assert CONTENT["ERR_EMAIL_INVALID"] in body


def test_null_character_error_is_arabic(client, game, phase_registration):
    body = client.post(f"/register/{game.slug}/", {**VALID, "full_name": "a\x00b"}).content.decode()
    _no_english(body)
    assert CONTENT["ERR_INVALID_VALUE"] in body


def test_bad_phone_gets_the_arabic_phone_message(client, game, phase_registration):
    body = client.post(f"/register/{game.slug}/", {**VALID, "phone": "12"}).content.decode()
    _no_english(body)
    # was the generic ERR_RETRY until the 2026-12-07 rehearsal (see test_rehearsal_2026_12_07)
    assert CONTENT["ERR_PHONE_INVALID"] in body


# ---------------------------------------------------------------- finding 2


@pytest.mark.parametrize("path", ["/staff/results/", "/staff/checkin/"])
def test_anonymous_staff_page_redirects_to_login(client, path):
    response = client.get(path)
    assert response.status_code == 302
    assert response["Location"] == f"/staff/login/?next={path}"


@pytest.mark.parametrize("path", ["/staff/results/", "/staff/checkin/"])
def test_signed_in_without_permission_still_gets_403(client, path):
    User.objects.create_user("nobody", password="x", is_staff=True)
    client.login(username="nobody", password="x")
    assert client.get(path).status_code == 403


# ---------------------------------------------------------------- finding 3


def test_vote_post_before_window_is_themed_arabic_403(client):
    set_phase(Phase.PRE)
    response = client.post("/vote/", {})
    assert response.status_code == 403
    assert CONTENT["PHASE_SOON"] in response.content.decode()
    assert "no-store" in response["Cache-Control"]


def test_vote_post_after_window_is_themed_arabic_403(client):
    set_phase(Phase.PERMITS)
    response = client.post("/vote/", {})
    assert response.status_code == 403
    assert CONTENT["VOTE_CLOSED"] in response.content.decode()


def test_registration_post_outside_window_is_themed_arabic_403(client, game):
    set_phase(Phase.VOTE)
    response = client.post(f"/register/{game.slug}/", VALID)
    assert response.status_code == 403
    assert CONTENT["PHASE_SOON"] in response.content.decode()
    assert "no-store" in response["Cache-Control"]


@pytest.mark.real_privacy_notice
def test_registration_post_with_unfinished_notice_is_themed_arabic_403(client, game):
    set_phase(Phase.REGISTRATION)  # phase is open, but the privacy notice still has placeholders
    response = client.post(f"/register/{game.slug}/", VALID)
    assert response.status_code == 403
    assert CONTENT["REG_CLOSED"] in response.content.decode()
    assert "no-store" in response["Cache-Control"]


# ---------------------------------------------------------------- finding 6


def _render(source, **context):
    return Template("{% load ui %}" + source).render(Context(context))


def test_fill_puts_value_at_the_placeholder():
    out = _render("{% fill text game=game %}", text="تم تأكيد تسجيلك في {game}!", game="روكيت ليج")
    assert out == "تم تأكيد تسجيلك في روكيت ليج!"


def test_fill_escapes_values_and_keeps_wrapper_markup():
    out = _render(
        "{% fill text user=user wrap='<b dir=\"auto\">%s</b>' %}",
        text="بواسطة {user}",
        user="<script>x</script>",
    )
    assert out == 'بواسطة <b dir="auto">&lt;script&gt;x&lt;/script&gt;</b>'


def test_fill_handles_two_placeholders():
    out = _render("{% fill text counted=1 held=2 %}", text="أ: {counted} · ب: {held}")
    assert out == "أ: 1 · ب: 2"


def test_vote_form_number_is_inside_the_sentence(client, candidate_games):
    """Originally: the pick-3 count sat inside the Arabic sentence. Since the 2026-12-16
    vote redefinition the instruction has no number — assert it renders whole instead."""
    set_phase(Phase.VOTE)
    body = client.get("/vote/").content.decode()
    assert CONTENT["VOTE_INSTR"] in body


def test_vote_results_values_sit_after_their_labels(client):
    set_phase(Phase.PERMITS)
    body = client.get("/vote/results/").content.decode()
    assert re.search(r"الأصوات المحتسبة:\s*<span[^>]*>0</span>\s*·", body)
    assert re.search(r"مستبعدة:\s*<span[^>]*>0</span>", body)


def test_manage_page_confirmed_shows_game_name_in_the_sentence(client, game, phase_registration):
    _, token = services.register(
        full_name="P", phone="+966550000001", email="", game=game, game_player_id="t1"
    )
    body = client.get(f"/r/{token}/").content.decode()
    assert "تم تأكيد تسجيلك في روكيت ليج" in body
    assert "في !" not in body


def test_manage_page_waitlist_position_is_inside_the_parentheses(client, game, phase_registration):
    fill_confirmed(game, 16)
    _, token = services.register(
        full_name="P", phone="+966550000002", email="", game=game, game_player_id="t2"
    )
    body = client.get(f"/r/{token}/").content.decode()
    assert re.search(r"\(ترتيبك:\s*<span[^>]*>1</span>\)", body)


def test_staff_bar_username_is_escaped_and_after_its_label(client):
    from django.core.management import call_command

    call_command("setup_roles")
    user = User.objects.create_user("<i>x</i>", password="x", is_staff=True)
    from django.contrib.auth.models import Group

    user.groups.add(Group.objects.get(name="referee"))
    client.login(username="<i>x</i>", password="x")
    body = client.get("/staff/results/").content.decode()
    assert "<i>x</i>" not in body
    assert re.search(r"مسجّل الدخول باسم\s*<b[^>]*>&lt;i&gt;x&lt;/i&gt;</b>", body)


# ---------------------------------------------------------------- finding 7


def test_manage_email_status_is_arabic(game, phase_registration):
    services.register(
        full_name="P", phone="+966550000003", email="a@example.com", game=game, game_player_id="t3"
    )
    body = OutboxEmail.objects.get().body_text
    assert "Confirmed" not in body and "Waitlisted" not in body
    assert f"حالة التسجيل: {CONTENT['EMAIL_STATUS_CONFIRMED']}." in body


def test_manage_email_waitlisted_status_is_arabic(game, phase_registration):
    fill_confirmed(game, 16)
    services.register(
        full_name="P", phone="+966550000004", email="b@example.com", game=game, game_player_id="t4"
    )
    body = OutboxEmail.objects.get().body_text
    assert "Waitlisted" not in body
    assert f"حالة التسجيل: {CONTENT['EMAIL_STATUS_WAITLISTED']}." in body


# ---------------------------------------------------------------- review follow-ups


def test_registration_form_after_the_window_says_closed_not_coming_soon(client, game):
    set_phase(Phase.EVENT)
    for response in (
        client.get(f"/register/{game.slug}/"),
        client.post(f"/register/{game.slug}/", VALID),
    ):
        body = response.content.decode()
        assert CONTENT["REG_CLOSED"] in body
        assert CONTENT["PHASE_SOON"] not in body


def test_regenerated_link_email_for_a_withdrawn_player_says_withdrawn(game, phase_registration):
    registration, token = services.register(
        full_name="P", phone="+966550000005", email="c@example.com", game=game, game_player_id="t5"
    )
    services.withdraw(registration)
    OutboxEmail.objects.all().delete()
    services.regenerate_manage_link(registration.player, None)
    body = OutboxEmail.objects.get().body_text
    assert f"حالة التسجيل: {CONTENT['EMAIL_STATUS_WITHDRAWN']}." in body
    assert CONTENT["EMAIL_STATUS_CONFIRMED"] not in body
