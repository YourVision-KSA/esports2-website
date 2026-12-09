"""Attendance badges — visitors + booth exhibitors (/attend/, docs/testing.md,
attendance-badges spec 2026-12-09).

The critical properties:
  * a valid registration creates a SENT invitation and queues the badge email in the
    same transaction;
  * a repeat phone+kind NEVER shows the badge link again (typing someone's phone must
    not hand out their door credential) — the stored email gets it instead;
  * the DB constraint (uniq_active_attendee_phone), not application code, is what stops
    two concurrent posts from creating two badges.
"""

import pytest
from django.contrib.auth.models import User

from conftest import run_concurrently, set_phase
from core.content import CONTENT
from core.models import OutboxEmail
from core.phases import Phase
from invitations import services
from invitations.models import Invitation

pytestmark = pytest.mark.django_db

ATTEND = "/attend/"
PHONE = "0512345678"
NORMALIZED = "+966512345678"


def _post(client, **overrides):
    data = {
        "kind": "visitor",
        "full_name": "زائر تجريبي",
        "phone": PHONE,
        "email": "visitor@example.com",
        "organization": "",
        "consent": "on",
        "cf-turnstile-response": "token",
    }
    data.update(overrides)
    return client.post(ATTEND, data)


# ---------------------------------------------------------------------------------
# Happy path
# ---------------------------------------------------------------------------------


def test_attend_creates_sent_invitation_and_queues_email(client, phase_registration):
    response = _post(client)
    assert response.status_code == 200

    invitation = Invitation.objects.get()
    assert invitation.kind == Invitation.Kind.VISITOR
    assert invitation.status == Invitation.Status.SENT
    assert invitation.sent_at is not None
    assert invitation.contact_phone == NORMALIZED  # normalized like Player.phone

    email = OutboxEmail.objects.get()
    assert email.to_email == "visitor@example.com"
    assert invitation.badge_url() in email.body_text
    assert CONTENT["INVITE_KIND"]["visitor"] in email.body_text

    body = response.content.decode()
    assert invitation.badge_url() in body  # shown ONCE, to the person who registered
    assert CONTENT["ATTEND_SAVE_LINK"] in body
    assert CONTENT["ATTEND_WHATSAPP"] in body


def test_attend_booth_carries_the_org_and_registers(client, phase_registration):
    response = _post(client, kind="booth", organization="شركة الرؤية")
    assert response.status_code == 200
    invitation = Invitation.objects.get()
    assert invitation.kind == Invitation.Kind.BOOTH
    assert invitation.organization == "شركة الرؤية"


def test_attend_works_during_the_event_phase(client, phase_event):
    assert _post(client).status_code == 200
    assert Invitation.objects.count() == 1


# ---------------------------------------------------------------------------------
# Duplicates: email-only recovery, never an on-screen credential
# ---------------------------------------------------------------------------------


def test_attend_duplicate_phone_resends_email_only(client, phase_registration):
    _post(client)
    invitation = Invitation.objects.get()
    assert OutboxEmail.objects.count() == 1

    # Same phone again — even with a DIFFERENT typed email address.
    response = _post(client, email="attacker@example.com", full_name="شخص آخر")
    assert response.status_code == 200
    assert Invitation.objects.count() == 1  # nothing new

    emails = list(OutboxEmail.objects.order_by("pk"))
    assert len(emails) == 2
    assert emails[1].to_email == "visitor@example.com"  # the STORED address, not the typed one

    body = response.content.decode()
    assert CONTENT["ATTEND_DUP"] in body
    assert invitation.token not in body  # the credential is never re-shown


def test_attend_same_phone_can_hold_visitor_and_booth_badges(client, phase_registration):
    _post(client)
    _post(client, kind="booth", organization="بوث")
    assert Invitation.objects.count() == 2  # the constraint is per kind


@pytest.mark.concurrency
@pytest.mark.django_db(transaction=True)
def test_attend_duplicate_phone_race(phase_registration):
    """Two simultaneous registrations with one phone → exactly one row; the DB
    constraint decides, whatever the interleaving."""

    def submit():
        return services.register_attendee(
            kind=Invitation.Kind.VISITOR,
            full_name="زائر",
            phone=NORMALIZED,
            email="visitor@example.com",
        )

    results = run_concurrently(submit, submit)
    assert [exc for _, exc in results] == [None, None]
    assert Invitation.objects.count() == 1
    assert sum(1 for (_, created), _exc in results if created) == 1


# ---------------------------------------------------------------------------------
# Form validation
# ---------------------------------------------------------------------------------


def test_attend_booth_requires_org(client, phase_registration):
    response = _post(client, kind="booth", organization="")
    assert response.status_code == 200
    assert CONTENT["ATTEND_ERR_ORG"] in response.content.decode()
    assert not Invitation.objects.exists()


def test_attend_email_required_and_phone_validated(client, phase_registration):
    response = _post(client, email="")
    assert CONTENT["ERR_REQUIRED"] in response.content.decode()
    response = _post(client, phone="12345")
    assert CONTENT["ERR_PHONE_INVALID"] in response.content.decode()
    assert not Invitation.objects.exists()


# ---------------------------------------------------------------------------------
# Gates: phase, privacy notice, Turnstile
# ---------------------------------------------------------------------------------


@pytest.mark.parametrize("phase", [Phase.PRE, Phase.VOTE, Phase.PERMITS])
def test_attend_closed_before_registration(client, db, phase):
    set_phase(phase)
    assert CONTENT["PHASE_SOON"] in client.get(ATTEND).content.decode()
    assert _post(client).status_code == 403
    assert not Invitation.objects.exists()


def test_attend_closed_after_archive(client, db):
    set_phase(Phase.ARCHIVE)
    assert CONTENT["ATTEND_CLOSED"] in client.get(ATTEND).content.decode()
    assert _post(client).status_code == 403


@pytest.mark.real_privacy_notice
def test_attend_requires_privacy_notice(client, phase_registration):
    """Personal data is never collected under an unfinished privacy notice (audit
    2026-11-13, finding 4) — same gate as tournament registration."""
    assert CONTENT["ATTEND_CLOSED"] in client.get(ATTEND).content.decode()
    assert _post(client).status_code == 403
    assert not Invitation.objects.exists()


@pytest.mark.parametrize("verdict", [False, None])
def test_attend_turnstile_rejected(client, phase_registration, monkeypatch, verdict):
    monkeypatch.setattr("core.turnstile.verify", lambda token, ip="": verdict)
    response = _post(client)
    assert response.status_code == 400
    assert CONTENT["ERR_RETRY"] in response.content.decode()
    assert not Invitation.objects.exists()


# ---------------------------------------------------------------------------------
# Badge page labels + door check-in
# ---------------------------------------------------------------------------------


def _attendee(kind=Invitation.Kind.VISITOR, **kwargs):
    invitation, _created = services.register_attendee(
        kind=kind,
        full_name=kwargs.pop("full_name", "زائر تجريبي"),
        phone=kwargs.pop("phone", NORMALIZED),
        email=kwargs.pop("email", "visitor@example.com"),
        **kwargs,
    )
    return invitation


def test_visitor_booth_badge_labels(client, db):
    visitor = _attendee()
    booth = _attendee(kind=Invitation.Kind.BOOTH, phone="+966512345679", organization="شركة الرؤية")

    body = client.get(f"/invite/{visitor.token}/badge/").content.decode()
    assert CONTENT["BADGE_VISITOR"] in body and "badge--visitor" in body

    body = client.get(f"/invite/{booth.token}/badge/").content.decode()
    assert CONTENT["BADGE_BOOTH"] in body and "badge--booth" in body
    assert "شركة الرؤية" in body  # the booth's name prints on its badge


def test_vip_badge_keeps_the_guest_label(client, db):
    vip = Invitation.objects.create(
        guest_name="ضيف مهم", status=Invitation.Status.SENT, contact_email="vip@example.com"
    )
    body = client.get(f"/invite/{vip.token}/badge/").content.decode()
    assert CONTENT["BADGE_GUEST"] in body and "badge--vip" in body


def test_visitor_checkin_at_door(db):
    """A self-registered badge rides the existing door machinery: born SENT, so it
    checks in once; the second scan reports ALREADY."""
    actor = User.objects.create_user("door1", password="x", is_staff=True)
    invitation = _attendee()

    result, checked = services.check_in(invitation.token, actor)
    assert result == services.CheckInResult.OK
    assert checked.status == Invitation.Status.CHECKED_IN

    result, _ = services.check_in(invitation.token, actor)
    assert result == services.CheckInResult.ALREADY


def test_vip_print_list_excludes_attendees(client, db):
    Invitation.objects.create(
        guest_name="VIP-GUEST", status=Invitation.Status.SENT, contact_email="v@example.com"
    )
    _attendee(full_name="SELF-REGISTERED")
    admin = User.objects.create_superuser("boss", password="x")
    client.force_login(admin)
    body = client.get("/staff/print/vips/").content.decode()
    assert "VIP-GUEST" in body
    assert "SELF-REGISTERED" not in body
