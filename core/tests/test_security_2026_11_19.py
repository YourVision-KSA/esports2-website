"""Regression tests for the security assessment of 2026-11-19 (core app):
YV-07 network keys, YV-37 admin history purge, YV-38 staff login, YV-40 secret headers,
and the critic's /beacon/3d limit. Several started as the reviewers' PoC tests."""

import re

import pytest
from django.contrib.admin.models import LogEntry
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import override_settings
from django_otp.oath import totp
from django_otp.plugins.otp_totp.models import TOTPDevice

from core.models import SiteConfig, StaffLoginFailure, TierStat
from core.security import network_key, secret_matches
from core.staff_login import INVALID_LOGIN, THROTTLED

pytestmark = pytest.mark.django_db


# ------------------------------------------------------------------ YV-07 network key


@pytest.mark.parametrize(
    "ip, expected",
    [
        ("203.0.113.7", "203.0.113.7/32"),
        ("2001:db8:1:2::9", "2001:db8:1:2::/64"),
        ("2001:db8:1:2:ffff:ffff:ffff:ffff", "2001:db8:1:2::/64"),
        ("::ffff:203.0.113.7", "203.0.113.7/32"),  # IPv4-mapped = that IPv4 address
        ("64:ff9b::cb00:7107", "64:ff9b::cb00:7107/128"),  # NAT64: one IPv4 inside
        ("not-an-ip", "not-an-ip"),
        ("", ""),
    ],
)
def test_network_key_groups_ipv6_by_64(ip, expected):
    assert network_key(ip) == expected


# --------------------------------------------------------------- YV-40 secret headers


@override_settings(CF_ORIGIN_TOKEN="abc")
@pytest.mark.parametrize("sent", ["ÿ", "é", "abcé"])
def test_non_ascii_origin_token_is_403_not_500(client, sent):
    client.raise_request_exception = False
    assert client.get("/", HTTP_X_ORIGIN_TOKEN=sent).status_code == 403


@override_settings(INTERNAL_TOKEN="abc")
@pytest.mark.parametrize("sent", ["é", "ÿ"])
def test_non_ascii_internal_token_is_403_not_500(client, sent):
    client.raise_request_exception = False
    assert client.post("/internal/outbox/", HTTP_X_INTERNAL_TOKEN=sent).status_code == 403


def test_secret_matches_never_raises():
    assert secret_matches("abc", "abc")
    assert not secret_matches("一", "abc")
    assert not secret_matches("\udcff", "abc")  # lone surrogate
    assert not secret_matches("", "")  # an unset secret never matches


# ------------------------------------------------------------- YV-37 admin history


def test_purge_pii_anonymizes_names_in_the_admin_history(client):
    """Reviewer PoC test_verify_logentry: a VIP added through the admin left their name
    in django_admin_log.object_repr after the purge."""
    admin = get_user_model().objects.create_superuser("root", "r@example.invalid", "x" * 16)
    client.force_login(admin)
    response = client.post(
        "/staff/invitations/invitation/add/",
        {
            "kind": "vip",  # the admin form preselects the default (attendance badges 2026-12-09)
            "guest_name": "VIP Secret Name",
            "organization": "Org",
            "contact_email": "",
            "contact_phone": "",
        },
    )
    assert response.status_code == 302
    assert LogEntry.objects.filter(object_repr__contains="VIP Secret Name").exists()

    cfg = SiteConfig.get_solo()
    cfg.archived = True
    cfg.save()
    call_command("purge_pii", "--yes")

    assert not LogEntry.objects.filter(object_repr__contains="VIP Secret Name").exists()
    entry = LogEntry.objects.get()
    assert entry.object_repr == "purged" and entry.user == admin  # who/when is kept


# ------------------------------------------------------------------ YV-38 staff login

PASSWORD = "Correct-Horse-Battery-9"


@pytest.fixture
def staff_user(django_user_model):
    user = django_user_model.objects.create_user(
        "referee", password=PASSWORD, is_staff=True, is_superuser=True
    )
    device = TOTPDevice.objects.create(user=user, name="phone", confirmed=True)
    return user, device


def _code(device):
    return str(totp(device.bin_key, step=device.step, t0=device.t0, digits=device.digits)).zfill(
        device.digits
    )


@pytest.fixture
def otp_login_page():
    """The login page staff really get: esports/urls.py installs it on admin.site. Nothing
    is patched here (patching before the URLconf is first imported would restore the
    attribute to None afterwards and silently switch later tests to another page); the
    fixture only fails loudly if that default is ever removed."""
    from django.contrib import admin

    import esports.urls  # noqa: F401  (sets admin.site.login_template)

    assert admin.site.login_template == "core/staff_login.html"


def _login(client, username, password, code="", ip="198.51.100.10"):
    return client.post(
        "/staff/login/?next=/staff/",
        {"username": username, "password": password, "otp_token": code, "next": "/staff/"},
        REMOTE_ADDR=ip,
    )


def _page(response):
    """The page without its per-request CSRF token."""
    return re.sub(r'name="csrfmiddlewaretoken" value="[^"]+"', "", response.content.decode())


@override_settings(REQUIRE_2FA=True)
def test_staff_login_does_not_reveal_a_correct_password(client, staff_user, otp_login_page):
    wrong_password = _login(client, "referee", "wrong-password")
    right_password_no_code = _login(client, "referee", PASSWORD)
    right_password_bad_code = _login(client, "referee", PASSWORD, code="000000")
    for response in (wrong_password, right_password_no_code, right_password_bad_code):
        assert response.status_code == 200
        assert INVALID_LOGIN in response.content.decode()
        assert "OTP Device" not in response.content.decode()
    assert _page(right_password_no_code) == _page(wrong_password)
    assert _page(right_password_bad_code) == _page(wrong_password)


@override_settings(REQUIRE_2FA=True)
def test_staff_login_succeeds_in_one_step_with_password_and_code(client, staff_user):
    user, device = staff_user
    response = _login(client, "referee", PASSWORD, code=_code(device))
    assert response.status_code == 302 and response["Location"] == "/staff/"
    assert client.session["_auth_user_id"] == str(user.pk)
    assert client.session["otp_device_id"] == device.persistent_id  # session is verified
    assert not StaffLoginFailure.objects.exists()


@override_settings(REQUIRE_2FA=True, STAFF_LOGIN_FAILURES_PER_ACCOUNT=3)
def test_staff_login_is_throttled_per_account(client, staff_user):
    _, device = staff_user
    for i in range(3):  # spread over many networks: still one account
        _login(client, "Referee", f"guess-{i}", ip=f"203.0.113.{i}")
    # Now even the right password and code are not checked: throttled.
    response = _login(client, "referee", PASSWORD, code=_code(device), ip="198.51.100.99")
    assert response.status_code == 200
    assert THROTTLED in response.content.decode()
    assert "_auth_user_id" not in client.session
    stored = StaffLoginFailure.objects.values_list("username_hash", "network_hash")
    assert all("referee" not in u.lower() and "203.0.113" not in n for u, n in stored)


@override_settings(REQUIRE_2FA=True, STAFF_LOGIN_FAILURES_PER_NETWORK=3)
def test_staff_login_is_throttled_per_network(client, staff_user):
    _, device = staff_user
    for i in range(3):  # credential stuffing: many usernames, one IPv6 /64
        _login(client, f"user{i}", "pw", ip=f"2001:db8:1:2::{i + 1}")
    blocked = _login(client, "referee", PASSWORD, code=_code(device), ip="2001:db8:1:2::99")
    assert THROTTLED in blocked.content.decode()
    other_network = _login(client, "referee", PASSWORD, code=_code(device), ip="2001:db8:9::1")
    assert other_network.status_code == 302


@override_settings(REQUIRE_2FA=False)
def test_password_only_login_still_works_where_2fa_is_off(client, staff_user):
    assert _login(client, "referee", PASSWORD).status_code == 302


@override_settings(REQUIRE_2FA=True, STAFF_LOGIN_FAILURES_PER_ACCOUNT=2)
def test_unlock_staff_login_command_clears_the_throttle(client, staff_user):
    """Event-day unlock runbook (docs/operations.md → Staff login throttle)."""
    _, device = staff_user
    for i in range(2):
        _login(client, "referee", f"guess-{i}")
    throttled = _login(client, "referee", PASSWORD, code=_code(device))
    assert THROTTLED in throttled.content.decode()

    call_command("unlock_staff_login")
    assert not StaffLoginFailure.objects.exists()
    unlocked = _login(client, "referee", PASSWORD, code=_code(device))
    assert unlocked.status_code == 302 and unlocked["Location"] == "/staff/"


# ------------------------------------------------------------- critic: /beacon/3d


def _beacon(client, ip):
    return client.post(
        "/beacon/3d",
        "o=mid&d=mobile",
        content_type="application/x-www-form-urlencoded",
        REMOTE_ADDR=ip,
    )


@override_settings(BEACON_PER_NETWORK_10MIN=3)
def test_beacon_is_limited_per_network_without_cloudflare(client):
    for i in range(3):
        assert _beacon(client, f"2001:db8:5:6::{i + 1}").status_code == 204
    # same IPv6 /64, new address: over the limit, not counted
    assert _beacon(client, "2001:db8:5:6::abcd").status_code == 429
    assert TierStat.objects.get().count == 3
    # another network still counts
    assert _beacon(client, "203.0.113.50").status_code == 204
    assert TierStat.objects.get().count == 4


@override_settings(BEACON_PER_NETWORK_10MIN=2)
def test_invalid_beacons_do_not_use_up_the_network_allowance(client):
    """Validation before counting: junk or oversized POSTs (one broken client on a campus
    NAT) must not suppress the real beacons the statistic depends on."""
    ip = "198.51.100.77"  # not used by any other beacon test (the cache survives tests)
    form = "application/x-www-form-urlencoded"
    for body, status in [
        ("o=ultra&d=mobile", 400),
        ("o=mid&d=fridge", 400),
        ("", 400),
        ("o=mid&d=mobile&pad=" + "x" * 300, 413),
    ]:
        response = client.post("/beacon/3d", body, content_type=form, REMOTE_ADDR=ip)
        assert response.status_code == status
    # The full allowance is still there for real beacons.
    assert _beacon(client, ip).status_code == 204
    assert _beacon(client, ip).status_code == 204
    assert _beacon(client, ip).status_code == 429
    assert TierStat.objects.get(outcome="mid", device="mobile").count >= 2


# ---------------------------------------------------------------------------------
# The login PAGE itself (QA 2026-12-15): every test above posts the fields directly, so
# none of them noticed that the page staff were given had no code field at all.
# ---------------------------------------------------------------------------------


def _input_names(html):
    return set(re.findall(r'<input[^>]*\bname="([^"]+)"', html))


@override_settings(REQUIRE_2FA=True)
def test_staff_login_page_has_the_code_field_before_any_password_is_typed(client, db):
    """No fixture here on purpose: this is the template esports/urls.py installs."""
    html = client.get("/staff/login/?next=/staff/").content.decode()
    assert {"username", "password", "otp_token"} <= _input_names(html)
    assert 'autocomplete="one-time-code"' in html
    assert "otp_device" not in html and "otp_challenge" not in html


@override_settings(REQUIRE_2FA=True)
def test_staff_can_sign_in_using_only_the_fields_the_page_shows(client, staff_user):
    """Fill what the page offers — nothing else — and the session must be signed in."""
    _, device = staff_user
    names = _input_names(client.get("/staff/login/?next=/staff/").content.decode())
    typed = {"username": "referee", "password": PASSWORD, "otp_token": _code(device)}
    response = client.post(
        "/staff/login/?next=/staff/",
        {k: v for k, v in {**typed, "next": "/staff/"}.items() if k in names},
    )
    assert response.status_code == 302 and response["Location"] == "/staff/"
    assert "_auth_user_id" in client.session


@override_settings(REQUIRE_2FA=False)
def test_staff_login_page_has_no_code_field_when_2fa_is_off(client, db):
    html = client.get("/staff/login/").content.decode()
    assert "otp_token" not in _input_names(html)
