"""Security review 2026-12-15, finding 1 (invitations): malformed tokens are a 404 / the
existing "invalid" answer, never a 500.

A NUL byte in a string that reaches PostgreSQL raises ValueError. The Django test client
re-raises server errors, so on the unfixed code these tests fail with that exception."""

import pytest
from django.contrib.auth.models import Group, User
from django.core.management import call_command

from core.content import CONTENT
from invitations.models import Invitation

pytestmark = pytest.mark.django_db

BAD_TOKENS = ["a%00b", "a%0Ab", "a b", "a.b", "%C3%A9", "x" * 65]


@pytest.fixture
def door_client(client):
    call_command("setup_roles")
    user = User.objects.create_user("door1", password="x", is_staff=True)
    user.groups.add(Group.objects.get(name="door"))
    client.login(username="door1", password="x")
    return client


@pytest.mark.parametrize("token", BAD_TOKENS)
@pytest.mark.parametrize("suffix", ["", "badge/"])
def test_malformed_invite_token_is_the_same_404_as_an_unknown_one(client, token, suffix):
    unknown = client.get(f"/invite/{'u' * 32}/{suffix}")
    response = client.get(f"/invite/{token}/{suffix}")
    assert unknown.status_code == response.status_code == 404
    assert unknown.content == response.content  # uniform: no oracle


@pytest.mark.parametrize("token", BAD_TOKENS)
@pytest.mark.parametrize("suffix", ["", "badge/", "withdraw/"])
def test_malformed_player_token_is_a_404(client, token, suffix):
    assert client.get(f"/r/{token}/{suffix}").status_code == 404


def test_real_token_still_works(client):
    inv = Invitation.objects.create(guest_name="ضيف", status=Invitation.Status.SENT)
    assert client.get(f"/invite/{inv.token}/").status_code == 200
    assert client.get(f"/invite/{inv.token}/badge/").status_code == 200


def test_is_token_shape():
    from core.security import is_token

    assert is_token("Ab0_-" * 6)
    assert not any(map(is_token, ["", "a\x00b", "a b", "é", "x" * 65, "a\n"]))


@pytest.mark.parametrize("action", ["lookup", "confirm"])
@pytest.mark.parametrize("kind", ["", "player"])
@pytest.mark.parametrize("token", ["a\x00b", "x" * 5000, "https://x.sa/invite/a\x00b/"])
def test_door_lookup_and_confirm_with_malformed_token_say_invalid(door_client, action, kind, token):
    response = door_client.post("/staff/checkin/", {"action": action, "kind": kind, "token": token})
    assert response.status_code == 200
    assert CONTENT["CHECKIN_INVALID"] in response.content.decode()


def test_door_search_with_nul_byte_says_invalid_instead_of_500(door_client):
    Invitation.objects.create(guest_name="سارة", status=Invitation.Status.SENT)
    response = door_client.get("/staff/checkin/", {"q": "س\x00ارة"})
    assert response.status_code == 200
    body = response.content.decode()
    assert CONTENT["CHECKIN_INVALID"] in body
    assert "سارة" not in body.replace("س\x00ارة", "")  # nothing was searched


def test_door_search_still_finds_guests(door_client):
    Invitation.objects.create(guest_name="سارة", status=Invitation.Status.SENT)
    assert "سارة" in door_client.get("/staff/checkin/", {"q": "سار"}).content.decode()


def test_player_manage_tokens_were_never_sent_to_the_database_raw():
    """Finding 1a asked whether /r/<token>/ shares the NUL bug. It did not: the view hashes
    the token (SHA-256) before the lookup, so a NUL byte never reached PostgreSQL. This
    passes on main too; the path converter above only makes the 404 uniform and early."""
    from django.http import Http404

    from registration.views import _get_registration_or_404

    with pytest.raises(Http404):
        _get_registration_or_404("a\x00b")
