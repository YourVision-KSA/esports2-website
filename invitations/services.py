"""Check-in: race-safe single use (docs/data-model.md). The conditional UPDATE
guarantees exactly one concurrent scan succeeds."""

from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, connection, transaction
from django.utils import timezone

from core import audit

from .models import Invitation


class CheckInResult:
    OK = "ok"
    ALREADY = "already"
    INVALID = "invalid"


# Badge emails are throttled per address within this window (reviews 2026-12-09 and
# 2026-12-13). Without it, anyone who can solve Turnstile could bomb an inbox: by
# replaying one phone number (the repeat path) or by typing the victim's address with a
# new phone number each time (the create path).
#   * repeat registration: at most ONE re-send per stored row per window;
#   * new registration: at most settings.ATTEND_EMAILS_PER_ADDRESS badge emails to one
#     address per window. Over that the badge is still created and its link shown on
#     screen to the person who registered; only the email is skipped.
RESEND_WINDOW = timedelta(minutes=15)

# Advisory-lock namespace for "one address at a time" (any constant unique in this
# project): serialises concurrent registrations with the same email address, so the
# per-address cap below cannot be overshot by parallel posts.
_EMAIL_LOCK_NAMESPACE = 0x41_54_54  # "ATT"


class EmailLimitReached(Exception):
    """This address already holds settings.ATTEND_PER_EMAIL active self-registered
    badges. The view shows ATTEND_EMAIL_LIMIT (ask the organisers for more)."""


def _attend_subject() -> str:
    from core.content import CONTENT

    return CONTENT["EMAIL_ATTEND_SUBJECT"].format(site_name=CONTENT["SITE_NAME"])


def queue_badge_email(invitation: Invitation) -> None:
    """Queue the attendance-confirmation email with the badge link. Call inside the
    caller's transaction (core/outbox.py contract); the outbox clears the body after
    delivery, so the badge link (a door credential) is not kept once sent."""
    from core import outbox
    from core.content import CONTENT

    outbox.queue(
        invitation.contact_email,
        _attend_subject(),
        CONTENT["EMAIL_ATTEND_BODY"].format(
            name=invitation.guest_name,
            kind=CONTENT["INVITE_KIND"][invitation.kind],
            badge_url=invitation.badge_url(),
        ),
    )


def _badge_emails_in_window(address: str) -> int:
    """Badge emails queued to this address (any case) within RESEND_WINDOW."""
    from core.models import OutboxEmail

    since = timezone.now() - RESEND_WINDOW
    return OutboxEmail.objects.filter(
        to_email__iexact=address, subject=_attend_subject(), created_at__gte=since
    ).count()


def _lock_address(address: str) -> None:
    """Transaction-scoped advisory lock on one email address (released on commit or
    rollback). Call inside transaction.atomic()."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT pg_advisory_xact_lock(%s, hashtext(%s))",
            [_EMAIL_LOCK_NAMESPACE, address.lower()],
        )


def _active_badges_for(address: str) -> int:
    return (
        Invitation.objects.filter(contact_email__iexact=address)
        .exclude(kind=Invitation.Kind.VIP)
        .exclude(status=Invitation.Status.REVOKED)
        .count()
    )


def register_attendee(
    *, kind: str, full_name: str, phone: str, email: str, organization: str = ""
) -> tuple[Invitation | None, bool, bool]:
    """Self-service attendance registration (attendance-badges spec 2026-12-09).
    Returns (invitation, created, emailed). Raises EmailLimitReached when the address
    already holds settings.ATTEND_PER_EMAIL active self-registered badges.

    Created rows start SENT, so they can check in at the door (check_in below). The
    confirmation email is queued in the same transaction unless the address has
    already had its share of badge emails this window (RESEND_WINDOW); `emailed` says
    which, so the page never claims an email that was not sent.

    A repeat registration (same kind + phone, not revoked) creates nothing and instead
    re-queues the email to the ORIGINAL stored address — at most once per
    RESEND_WINDOW, and only if that row has an address at all (a staff-created row may
    not). The badge link is never shown to the repeat submitter: typing someone's phone
    number must not hand out their door credential.
    """
    try:
        with transaction.atomic():
            _lock_address(email)
            if _active_badges_for(email) >= settings.ATTEND_PER_EMAIL:
                raise EmailLimitReached
            invitation = Invitation.objects.create(
                kind=kind,
                guest_name=full_name,
                organization=organization,
                contact_email=email,
                contact_phone=phone,
                status=Invitation.Status.SENT,
                sent_at=timezone.now(),
            )
            emailed = _badge_emails_in_window(email) < settings.ATTEND_EMAILS_PER_ADDRESS
            if emailed:
                queue_badge_email(invitation)
            return invitation, True, emailed
    except IntegrityError:
        # uniq_active_attendee_phone: this phone already holds an active badge of this
        # kind. Recover it and re-send the link to the address stored back then.
        existing = (
            Invitation.objects.filter(kind=kind, contact_phone=phone)
            .exclude(status=Invitation.Status.REVOKED)
            .first()
        )
        if existing is None or not existing.contact_email:
            return existing, False, False
        with transaction.atomic():
            _lock_address(existing.contact_email)
            if _badge_emails_in_window(existing.contact_email) == 0:
                queue_badge_email(existing)
        # Throttled repeats still count as "emailed": a link reached that address
        # within the window.
        return existing, False, True


def check_in(token: str, actor) -> tuple[str, Invitation | None]:
    """Returns (result, invitation). ALREADY includes who/when for the door staff."""
    updated = Invitation.objects.filter(token=token, status=Invitation.Status.SENT).update(
        status=Invitation.Status.CHECKED_IN,
        checked_in_at=timezone.now(),
        checked_in_by=actor,
    )
    invitation = Invitation.objects.filter(token=token).first()
    if updated == 1:
        audit.record(actor, "invitation.checkin", invitation)
        return CheckInResult.OK, invitation
    if invitation and invitation.status == Invitation.Status.CHECKED_IN:
        return CheckInResult.ALREADY, invitation
    return CheckInResult.INVALID, None


# ---------------------------------------------------------------------------------------
# Admin-side state changes (audit 2026-11-13, finding 2). The Django admin never edits
# Invitation.status directly; these are the only other ways the status moves, and each
# one writes an AuditLog row with before/after. Contact details are never logged.
# ---------------------------------------------------------------------------------------


def _transition(invitation_id, actor, action, allowed_from, to_status, **extra_fields):
    """Conditional single-row UPDATE (same pattern as check_in): only rows still in an
    allowed status change, so two staff acting at once cannot double-apply."""
    with transaction.atomic():
        invitation = Invitation.objects.select_for_update().filter(pk=invitation_id).first()
        if invitation is None or invitation.status not in allowed_from:
            return None
        before = invitation.status
        invitation.status = to_status
        for name, value in extra_fields.items():
            setattr(invitation, name, value)
        invitation.save(update_fields=["status", *extra_fields, "updated_at"])
        audit.record(
            actor, action, invitation, before={"status": before}, after={"status": to_status}
        )
        return invitation


def mark_sent(invitation: Invitation, actor) -> Invitation | None:
    """CREATED → SENT and queue the invitation email (same transaction)."""
    from core import outbox
    from core.content import CONTENT

    with transaction.atomic():
        updated = _transition(
            invitation.pk,
            actor,
            "invitation.sent",
            {Invitation.Status.CREATED},
            Invitation.Status.SENT,
            sent_at=timezone.now(),
        )
        if updated and updated.contact_email:
            outbox.queue(
                updated.contact_email,
                CONTENT["INVITE_TITLE"],
                f"{CONTENT['INVITE_BODY']}\n\n{updated.invite_url()}",
            )
        return updated


def revoke(invitation: Invitation, actor) -> Invitation | None:
    """CREATED/SENT → REVOKED. A checked-in invitation cannot be revoked."""
    return _transition(
        invitation.pk,
        actor,
        "invitation.revoke",
        {Invitation.Status.CREATED, Invitation.Status.SENT},
        Invitation.Status.REVOKED,
    )


def undo_checkin(invitation: Invitation, actor) -> Invitation | None:
    """CHECKED_IN → SENT, for a check-in recorded by mistake (admin only; the reversal
    named in docs/data-model.md → AuditLog). The QR code works again afterwards."""
    return _transition(
        invitation.pk,
        actor,
        "invitation.checkin_reversed",
        {Invitation.Status.CHECKED_IN},
        Invitation.Status.SENT,
        checked_in_at=None,
        checked_in_by=None,
    )
