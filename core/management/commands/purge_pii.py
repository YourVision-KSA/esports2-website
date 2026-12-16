"""End-of-life PII purge (docs/data-model.md → Retention, docs/operations.md).

Run at the published retention deadline. Keeps: Game, Match structure, AuditLog.
Removes: player PII, invitation contacts, outbox rows (bodies and addresses — failed ones
included), ballot signals, registration attempt hashes, staff-login failure hashes, the
free text staff typed into audit rows (removal and phone-release reasons — privacy review
2026-12-15; the action, model, object id and timestamps stay), and the names that the
Django admin wrote into its own history (django_admin_log.object_repr — security
assessment 2026-11-19, YV-37: a VIP added in the admin left "Guest Name [created]" there for good).
Winner display keeps the gamer tag only (per the privacy notice — DEC-08).

Safety (audit 2026-11-13): refuses unless the site is in the ARCHIVE phase (or --force),
so it cannot wipe names and phones mid-event; placeholders use the row's primary key, so
a second run cannot collide with the unique columns; gamer tags of registrations that are
no longer active (withdrawn/removed — never shown on a bracket) are blanked too.

The rules shared with `erase_person` (one person) live in core/erasure.py. What stays after
this command: Game, Match, Registration status + gamer tag of active registrations,
AuditLog (without typed text), ballot status + HMAC hashes + ASN (their key,
SIGNALS_SALT, is deleted by the runbook, which is what unlinks them — data-model.md →
Retention).
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from core.erasure import (
    INVITATION_SCRUB,
    anonymise_admin_history,
    anonymise_player,
    blank_audit_free_text,
)
from core.models import OutboxEmail, StaffLoginFailure
from core.phases import Phase, current_phase
from invitations.models import Invitation
from registration.models import Player, Registration, RegistrationAttempt
from voting.models import Ballot


class Command(BaseCommand):
    help = "Delete personal data at the retention deadline. IRREVERSIBLE."

    def add_arguments(self, parser):
        parser.add_argument("--yes", action="store_true", help="confirm the purge")
        parser.add_argument(
            "--force",
            action="store_true",
            help="run even though the site is not archived (staging/rehearsal only)",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if not options["yes"]:
            self.stderr.write("Refusing to run without --yes (this is irreversible).")
            return
        if current_phase() != Phase.ARCHIVE and not options["force"]:
            raise CommandError(
                "Refusing: the site is not archived (SiteConfig.archived). Archive first, "
                "or pass --force on a staging copy."
            )
        n_players = Player.objects.count()
        # Anonymize players: keep row + gamer-tag display on brackets, drop PII.
        for player in Player.objects.all():
            anonymise_player(player)
        Registration.objects.exclude(status__in=Registration.ACTIVE).update(game_player_id="")
        RegistrationAttempt.objects.all().delete()
        n_inv = Invitation.objects.count()
        Invitation.objects.all().update(**INVITATION_SCRUB)
        n_mail = OutboxEmail.objects.count()
        OutboxEmail.objects.all().delete()
        # Voter identity (vote definition 2026-12-16): wiped with the rest of the PII.
        # Blank values are exempt from the one-vote-per-person unique constraints.
        Ballot.objects.all().update(signals=None, voter_name="", voter_phone="", voter_email="")
        StaffLoginFailure.objects.all().delete()
        # Admin history of personal-data models: keep WHO did WHAT and WHEN (useful after
        # the event), drop the object's name. object_repr is the model's __str__ at the
        # time of the change (e.g. the guest's name); change_message lists changed field
        # NAMES only, never values, but is cleared too so nothing typed survives.
        n_log = anonymise_admin_history(
            [Player, Registration, Invitation, RegistrationAttempt, OutboxEmail]
        )
        # Free text typed by staff (a reason that names a person or a phone) lives in the
        # audit rows, which are kept: blank the text, keep the row.
        n_audit = blank_audit_free_text()
        self.stdout.write(
            self.style.SUCCESS(
                f"Purged PII: {n_players} players anonymized, "
                f"{n_inv} invitations scrubbed, {n_mail} outbox rows deleted, "
                f"{n_log} admin-history entries anonymized, "
                f"{n_audit} audit rows cleared of typed text."
            )
        )
        self.stdout.write("Remember: delete SIGNALS_SALT from the environment now.")
