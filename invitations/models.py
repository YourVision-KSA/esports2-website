"""VIP invitations (docs/data-model.md). The QR encodes /invite/<token>; check-in
is a single atomic conditional UPDATE so exactly one concurrent scan wins."""

import secrets

from django.conf import settings
from django.db import models


def new_invite_token() -> str:
    return secrets.token_urlsafe(24)  # >=128-bit


class Invitation(models.Model):
    class Status(models.TextChoices):
        CREATED = "created", "Created"
        SENT = "sent", "Sent"
        CHECKED_IN = "checked_in", "Checked in"
        REVOKED = "revoked", "Revoked"

    class Kind(models.TextChoices):
        # VIP rows are created by staff in the admin; VISITOR and BOOTH rows are
        # self-service via /attend/ (attendance-badges spec 2026-12-09). All three
        # share the same token, badge page and door check-in.
        VIP = "vip", "VIP guest"
        VISITOR = "visitor", "Visitor"
        BOOTH = "booth", "Booth exhibitor"

    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.VIP)
    guest_name = models.CharField(max_length=120)
    organization = models.CharField(max_length=120, blank=True)
    contact_email = models.EmailField(blank=True)
    contact_phone = models.CharField(max_length=20, blank=True)
    token = models.CharField(max_length=48, unique=True, default=new_invite_token)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.CREATED)
    sent_at = models.DateTimeField(null=True, blank=True)
    # When the attendance badge email was last queued for THIS row. The resend throttle
    # keys on it (invitations/services.py): an email about a different badge sharing
    # the same inbox must not swallow this badge's resend (team audit 2026-12-09).
    last_emailed_at = models.DateTimeField(null=True, blank=True)
    # When a self-service attendee ticked the privacy-notice box (like Player.consent_at).
    # NULL for staff-created rows: those people never saw the form. editable=False keeps it
    # out of the admin form; no template shows it (privacy review 2026-12-15).
    consent_at = models.DateTimeField(null=True, blank=True, editable=False)
    checked_in_at = models.DateTimeField(null=True, blank=True)
    checked_in_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        # The door role holds ONLY this permission (core/management/commands/setup_roles.py):
        # it opens /staff/checkin/ and nothing in the Django admin (audit 2026-11-13).
        permissions = [("checkin_invitation", "Can check guests in at the door")]
        constraints = [
            # Self-service kinds: one active badge per phone number per kind, enforced by
            # the database so two concurrent /attend/ posts cannot both create a row.
            # Staff-created VIP rows are exempt (their phone may be blank or shared), and
            # so are EMPTY phones: staff may record walk-in visitors without one, and the
            # end-of-life purge blanks every contact_phone in one UPDATE (review
            # 2026-12-09 — with "" included, two active visitor rows would collide).
            models.UniqueConstraint(
                fields=["kind", "contact_phone"],
                condition=(
                    ~models.Q(status="revoked")
                    & models.Q(kind__in=["visitor", "booth"])
                    & ~models.Q(contact_phone="")
                ),
                name="uniq_active_attendee_phone",
            )
        ]

    def __str__(self):
        return f"{self.guest_name} [{self.status}]"

    def invite_url(self) -> str:
        return f"{settings.SITE_BASE_URL}/invite/{self.token}/"

    def badge_url(self) -> str:
        """The print-ready badge page — what the attendance confirmation email links to."""
        return f"{settings.SITE_BASE_URL}/invite/{self.token}/badge/"
