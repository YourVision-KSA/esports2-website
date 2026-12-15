"""Data left behind after the purge, and failed mail (privacy review 2026-12-15, finding 4)."""

import pytest
from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import override_settings

from conftest import make_player, set_phase
from core import audit, outbox
from core.models import AuditLog, OutboxEmail
from core.phases import Phase
from registration import services
from voting.models import Ballot

pytestmark = pytest.mark.django_db


def test_purge_blanks_typed_reasons_but_keeps_the_audit_rows(game):
    """(a) A reviewer found an audit row holding a phone number and a name."""
    set_phase(Phase.REGISTRATION)
    staff = User.objects.create_user("staff", password="x", is_staff=True)
    reg, _ = services.register(
        full_name="Sara", phone="0551234567", email="", game=game, game_player_id="t"
    )
    services.remove_registrations([reg.pk], staff, "fake sign-up, phone 0551234567, Sara Otaibi")
    services.release_phone(reg.player, staff, "owner Sara asked by WhatsApp")
    audit.record(
        staff,
        "ballot.invalidate",
        model="voting.Ballot",
        object_id="3",
        after={"reason": "staff_bulk"},
    )
    rows_before = AuditLog.objects.count()
    set_phase(Phase.ARCHIVE)

    call_command("purge_pii", "--yes")

    assert AuditLog.objects.count() == rows_before  # nothing deleted
    removal = AuditLog.objects.get(action="registration.remove")
    assert removal.after["status"] == "removed" and removal.after["reason"] == ""
    assert removal.actor == staff and removal.object_id == str(reg.pk)
    assert AuditLog.objects.get(action="player.release_phone").after["reason"] == ""
    assert AuditLog.objects.get(action="ballot.invalidate").after["reason"] == ""
    text = " ".join(str(r.after) + str(r.before) for r in AuditLog.objects.all())
    assert "0551234567" not in text and "Sara" not in text


def test_a_failed_email_loses_its_body_at_the_final_failure():
    """(b) A mail that will never be sent again must not keep the manage link."""
    outbox.queue("a@example.com", "s", "Hello Sara: https://site/r/SECRETTOKEN/")
    with override_settings(EMAIL_BACKEND="core.tests.test_outbox.FailingBackend"):
        for _ in range(10):
            OutboxEmail.objects.update(next_attempt_at=None)
            outbox.send_due()
    email = OutboxEmail.objects.get()
    assert email.status == OutboxEmail.Status.FAILED
    assert email.body_text == ""
    assert email.to_email == "a@example.com" and email.subject == "s"  # the record stays


def test_a_retried_row_with_a_cleared_body_is_not_sent_empty(mailoutbox):
    """The admin "retry" action puts failed rows back in the queue; an empty mail must
    not go out — the row fails again with a reason."""
    OutboxEmail.objects.create(
        to_email="a@example.com", subject="s", body_text="", status=OutboxEmail.Status.QUEUED
    )
    assert outbox.send_due() == 0
    assert mailoutbox == []
    email = OutboxEmail.objects.get()
    assert email.status == OutboxEmail.Status.FAILED and "cleared" in email.last_error


def test_the_purge_leaves_no_failed_mail_at_all():
    OutboxEmail.objects.create(
        to_email="a@example.com",
        subject="s",
        body_text="https://site/r/TOKEN/",
        status=OutboxEmail.Status.FAILED,
    )
    set_phase(Phase.ARCHIVE)
    call_command("purge_pii", "--yes")
    assert not OutboxEmail.objects.exists()


def test_purge_strips_signals_but_keeps_status_and_hashes():
    """(c) Pinned: this is what docs/data-model.md → Retention says stays, until the
    key (SIGNALS_SALT) is deleted by the runbook."""
    ballot = Ballot.objects.create(
        token_hash="t" * 64,
        ip_hash="i" * 64,
        ua_hash="u" * 64,
        asn=64500,
        signals={"held_reason": "asn"},
        held_reason="asn",
        status=Ballot.Status.HELD,
    )
    set_phase(Phase.ARCHIVE)
    call_command("purge_pii", "--yes")
    ballot.refresh_from_db()
    assert ballot.signals is None
    assert ballot.status == Ballot.Status.HELD and ballot.ip_hash == "i" * 64


def test_a_purged_player_gets_a_new_badge_token_too():
    player = make_player(1)
    old = player.checkin_token
    set_phase(Phase.ARCHIVE)
    call_command("purge_pii", "--yes")
    player.refresh_from_db()
    assert player.checkin_token != old
