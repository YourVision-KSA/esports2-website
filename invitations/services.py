"""Check-in: race-safe single use (docs/data-model.md). The conditional UPDATE
guarantees exactly one concurrent scan succeeds."""

from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from core import audit

from .models import Invitation


class CheckInResult:
    OK = "ok"
    ALREADY = "already"
    INVALID = "invalid"


# A repeat /attend/ POST re-sends the badge email at most once per this window: without
# it, anyone who can solve Turnstile could bomb a stored address with its own
# door-credential link by replaying the same phone number (review 2026-12-09).
RESEND_WINDOW = timedelta(minutes=15)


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


def _recently_emailed(address: str) -> bool:
    from core.models import OutboxEmail

    since = timezone.now() - RESEND_WINDOW
    return OutboxEmail.objects.filter(
        to_email=address, subject=_attend_subject(), created_at__gte=since
    ).exists()


def register_attendee(
    *, kind: str, full_name: str, phone: str, email: str, organization: str = ""
) -> tuple[Invitation | None, bool, bool]:
    """Self-service attendance registration (attendance-badges spec 2026-12-09).
    Returns (invitation, created, emailed).

    Created rows start SENT: the confirmation email is queued in the same transaction,
    and only SENT badges can check in at the door (check_in above).

    A repeat registration (same kind + phone, not revoked) creates nothing and instead
    re-queues the email to the ORIGINAL stored address — at most once per
    RESEND_WINDOW, and only if that row has an address at all (a staff-created row may
    not; the caller shows different copy then). The badge link is never shown to the
    repeat submitter — typing someone's phone number must not hand out their door
    credential.
    """
    try:
        with transaction.atomic():
            invitation = Invitation.objects.create(
                kind=kind,
                guest_name=full_name,
                organization=organization,
                contact_email=email,
                contact_phone=phone,
                status=Invitation.Status.SENT,
                sent_at=timezone.now(),
            )
            queue_badge_email(invitation)
            return invitation, True, True
    except IntegrityError:
        # uniq_active_attendee_phone: this phone already holds an active badge of this
        # kind. Recover it and re-send the link to the address stored back then.
        existing = (
            Invitation.objects.filter(kind=kind, contact_phone=phone)
            .exclude(status=Invitation.Status.REVOKED)
            .first()
        )
        if existing and existing.contact_email:
            # Throttled repeats still count as "emailed": a link reached that address
            # within the window, so ATTEND-DUP's guidance (check your email) holds.
            if not _recently_emailed(existing.contact_email):
                with transaction.atomic():
                    queue_badge_email(existing)
            return existing, False, True
        return existing, False, False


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
