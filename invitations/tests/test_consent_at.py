"""Invitation.consent_at — when a self-registered attendee ticked the privacy-notice box
(privacy review 2026-12-15, finding 2), like Player.consent_at for players."""

import pytest
from django.utils import timezone

from invitations.models import Invitation

pytestmark = pytest.mark.django_db

DATA = {
    "kind": "visitor",
    "full_name": "زائر تجريبي",
    "phone": "0512345678",
    "email": "visitor@example.com",
    "organization": "",
    "consent": "on",
    "cf-turnstile-response": "token",
}


def test_self_registration_records_when_consent_was_given(client, phase_registration):
    before = timezone.now()
    assert client.post("/attend/", DATA).status_code == 200
    invitation = Invitation.objects.get()
    assert invitation.consent_at is not None
    assert before <= invitation.consent_at <= timezone.now()


def test_staff_created_invitations_have_no_consent_time():
    assert Invitation.objects.create(guest_name="VIP").consent_at is None


def test_a_repeat_registration_does_not_move_the_original_consent_time(client, phase_registration):
    client.post("/attend/", DATA)
    first = Invitation.objects.get().consent_at
    client.post("/attend/", DATA)
    assert Invitation.objects.get().consent_at == first


def test_consent_time_is_shown_nowhere_public(client, phase_registration):
    client.post("/attend/", DATA)
    invitation = Invitation.objects.get()
    stamp = invitation.consent_at.isoformat()[:16]
    for url in (invitation.invite_url(), invitation.badge_url()):
        body = client.get(url.replace("http://testserver", "").replace("https://testserver", ""))
        assert stamp not in body.content.decode()
    assert Invitation._meta.get_field("consent_at").editable is False  # not in the admin form
