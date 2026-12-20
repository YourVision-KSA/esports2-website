"""Erase ONE person's personal data on request (privacy notice S8; privacy review
2026-12-15, finding 3; runbook: docs/operations.md → Erasing one person).

    python manage.py erase_person --phone 0551234567            # report only
    python manage.py erase_person --phone 0551234567 --yes      # do it
    python manage.py erase_person --email name@example.com --yes   # votes only
    python manage.py erase_person --player-id 12 --yes
    python manage.py erase_person --invitation-id 7 --yes

It does for one person what `purge_pii` does for everyone (the shared rules are in
core/erasure.py), in ANY phase and after the draw:

  * the Player row stays, anonymised (name, phone, email, manage hash, badge token), so the
    bracket keeps pointing at it; the gamer tag on the person's registrations becomes
    `player-<id>`, so a played match shows a neutral name and never crashes;
  * before the draw the seat is released (the waitlist moves up, through the normal
    audited withdraw); once the person is in a drawn bracket the registration is left as it
    is — a referee decides about the slot — and the report says so;
  * invitations (VIP, visitor, booth) with the same phone are scrubbed like purge_pii
    scrubs them, their token is replaced (the QR/link stop working) and unused ones are
    revoked; a checked-in row keeps its status so attendance counts survive; the phone is
    blanked, so a later registration with that number inherits nothing;
  * outbox rows to the person's addresses are deleted — except, for an address that
    someone else also uses, only the rows that are about this person;
  * registration attempts (hashes) of the person are deleted;
  * typed free text in the person's audit rows is blanked, and the Django admin history of
    their rows is anonymised;
  * votes: every ballot with the person's phone (the --phone, or the player's or
    invitation's phone) or, with --email, the same email compared without case, gets its
    voter_name, voter_phone and voter_email blanked. Status, choices, team answer, the
    token/network/browser hashes, ASN, signals, reasons and created_at stay, so the tally
    does not change. `--email` matches ballots only: it does not look up players or
    invitations by address. A person known only from a ballot is erased. Afterwards the
    phone and email are free again: the same person could vote again;
  * ONE `person.erase` audit row with ids and counts only (ballot ids included).

The report prints ids and counts, never a name, phone or address: Cloud Run keeps job
output in its logs.
"""

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import Q, Value
from django.db.models.functions import Lower

from bracket.models import Match
from core import audit
from core.erasure import (
    INVITATION_SCRUB,
    anonymise_admin_history,
    anonymise_player,
    blank_audit_free_text,
    neutral_tag,
)
from core.models import AuditLog, OutboxEmail
from invitations.models import Invitation, new_invite_token
from registration import abuse, services
from registration.models import PHONE_RE, Player, Registration, RegistrationAttempt, normalize_phone
from voting.forms import normalize_email
from voting.models import Ballot


def _normalised_or_none(raw: str) -> str | None:
    try:
        return normalize_phone(raw)
    except ValidationError:
        return None


def _ballots_for(phone: str | None, email: str | None) -> list[Ballot]:
    """Ballots with this phone (as stored: the form normalises it) or this email. The email
    is compared with Lower() in the database, exactly like the unique constraint on
    ballots (voting/models.py)."""
    match = Q(pk__in=[])
    if phone is not None:
        match |= Q(voter_phone=phone)
    if email is not None:
        match |= Q(email_lower=Lower(Value(email)))
    return list(
        Ballot.objects.annotate(email_lower=Lower("voter_email")).filter(match).order_by("pk")
    )


def _invitations_with_phone(phone: str) -> list[Invitation]:
    """Invitations whose stored phone is this number, however staff typed it (VIP rows
    are entered by hand in the admin; self-service rows are already normalised)."""
    rows = Invitation.objects.exclude(contact_phone="")
    return [i for i in rows if _normalised_or_none(i.contact_phone) == phone]


def _is_erased_player(player: Player) -> bool:
    return player.full_name == f"player-{player.pk}" and player.phone == f"purged-{player.pk}"


def _is_erased_invitation(inv: Invitation) -> bool:
    return (
        inv.guest_name == INVITATION_SCRUB["guest_name"]
        and not inv.contact_email
        and not inv.contact_phone
        and inv.status in (Invitation.Status.REVOKED, Invitation.Status.CHECKED_IN)
    )


class Command(BaseCommand):
    help = "Erase one person's personal data (anonymise, keep the bracket). IRREVERSIBLE."

    def add_arguments(self, parser):
        parser.add_argument("--phone", help="the person's mobile number, as typed on the forms")
        parser.add_argument(
            "--email", help="a voter's email (votes only; players and invitations are not searched)"
        )
        parser.add_argument("--player-id", type=int, help="Player id (from the admin)")
        parser.add_argument("--invitation-id", type=int, help="Invitation id (from the admin)")
        parser.add_argument("--yes", action="store_true", help="do it (otherwise: report only)")

    # ------------------------------------------------------------------ selection

    def _select(self, options):
        chosen = [
            k for k in ("phone", "email", "player_id", "invitation_id") if options[k] is not None
        ]
        if len(chosen) != 1:
            raise CommandError(
                "Give exactly one of --phone, --email, --player-id, --invitation-id."
            )
        phone = None
        email = None
        players: list[Player] = []
        invitations: list[Invitation] = []
        if options["phone"] is not None:
            phone = _normalised_or_none(options["phone"])
            if phone is None:
                raise CommandError("That is not a Saudi mobile number.")
        elif options["email"] is not None:
            # Same rule as the vote form (voting.forms.normalize_email), after Django's own
            # validator, so "SARA@Ｅｘａｍｐｌｅ.com" finds the ballot the form stored.
            try:
                validate_email(options["email"])
                email = normalize_email(options["email"])
            except ValidationError:
                raise CommandError("That is not a valid email address.") from None
        elif options["player_id"] is not None:
            player = Player.objects.filter(pk=options["player_id"]).first()
            if player is None:
                raise CommandError("Found nothing for that --player-id.")
            players = [player]
            phone = player.phone if PHONE_RE.fullmatch(player.phone) else None
        else:
            inv = Invitation.objects.filter(pk=options["invitation_id"]).first()
            if inv is None:
                raise CommandError("Found nothing for that --invitation-id.")
            invitations = [inv]
            phone = _normalised_or_none(inv.contact_phone) if inv.contact_phone else None
        if phone is not None:
            players = list(
                {p.pk: p for p in [*players, *Player.objects.filter(phone=phone)]}.values()
            )
            found = {i.pk: i for i in [*invitations, *_invitations_with_phone(phone)]}
            invitations = list(found.values())
        ballots = _ballots_for(phone, email)
        if not players and not invitations and not ballots:
            raise CommandError("Found nothing for that selector; nothing was changed.")
        return phone, players, invitations, ballots

    # ------------------------------------------------------------------ plan

    def _plan(self, phone, players, invitations, ballots):
        player_ids = [p.pk for p in players]
        registrations = list(Registration.objects.filter(player_id__in=player_ids))
        reg_ids = [r.pk for r in registrations]
        in_bracket = {
            rid
            for row in Match.objects.filter(
                Q(player1__in=reg_ids) | Q(player2__in=reg_ids) | Q(winner__in=reg_ids)
            ).values_list("player1", "player2", "winner")
            for rid in row
            if rid in reg_ids
        }
        to_release = [
            r for r in registrations if r.status in Registration.ACTIVE and r.pk not in in_bracket
        ]

        addresses = {p.email.lower() for p in players if p.email} | {
            i.contact_email.lower() for i in invitations if i.contact_email
        }
        inv_ids = [i.pk for i in invitations]
        # Strings that tie a queued/sent mail to THIS person on an address others share.
        about_us = [i.token for i in invitations] + [p.full_name for p in players if p.full_name]
        outbox_delete, outbox_kept = [], 0
        for addr in sorted(addresses):
            rows = OutboxEmail.objects.filter(to_email__iexact=addr)
            shared = (
                Player.objects.exclude(pk__in=player_ids).filter(email__iexact=addr).exists()
                or Invitation.objects.exclude(pk__in=inv_ids)
                .filter(contact_email__iexact=addr)
                .exists()
            )
            if shared:
                ours = Q(pk__in=[])
                for text in about_us:
                    ours |= Q(body_text__contains=text)
                mine = list(rows.filter(ours).values_list("pk", flat=True))
                outbox_kept += rows.count() - len(mine)
                outbox_delete += mine
            else:
                outbox_delete += list(rows.values_list("pk", flat=True))

        attempts = Q(registration__in=reg_ids)
        if phone is not None:
            attempts |= Q(phone_hash=abuse.phone_hash(phone))
        attempt_ids = list(
            RegistrationAttempt.objects.filter(attempts).values_list("pk", flat=True)
        )

        audit_rows = AuditLog.objects.filter(
            Q(model=Player._meta.label, object_id__in=[str(i) for i in player_ids])
            | Q(model=Registration._meta.label, object_id__in=[str(i) for i in reg_ids])
            | Q(model=Invitation._meta.label, object_id__in=[str(i) for i in inv_ids])
        )
        return {
            "players": players,
            "registrations": registrations,
            "in_bracket": in_bracket,
            "to_release": to_release,
            "invitations": invitations,
            "outbox_delete": outbox_delete,
            "outbox_kept": outbox_kept,
            "attempt_ids": attempt_ids,
            "audit_rows": audit_rows,
            "ballots": ballots,
        }

    def _report(self, plan, verb):
        w = self.stdout.write
        w(
            f"{verb}: {len(plan['players'])} player(s) {[p.pk for p in plan['players']]}, "
            f"{len(plan['registrations'])} registration(s), "
            f"{len(plan['invitations'])} invitation(s) {[i.pk for i in plan['invitations']]}, "
            f"{len(plan['ballots'])} ballot(s) {[b.pk for b in plan['ballots']]}."
        )
        if plan["ballots"]:
            w("  ballots: name, phone, email blanked; status, choices kept (tally unchanged).")
        if plan["to_release"]:
            w(f"  {len(plan['to_release'])} seat(s) released; the waitlist moves up.")
        if plan["in_bracket"]:
            w(
                f"  {len(plan['in_bracket'])} registration(s) are in a drawn bracket: the slot "
                "stays (now shown as a neutral name); a referee decides about the match."
            )
        w(f"  {len(plan['outbox_delete'])} outbox row(s) deleted.")
        if plan["outbox_kept"]:
            w(
                f"  {plan['outbox_kept']} outbox row(s) kept: the address is shared with "
                "someone else."
            )
        w(f"  {len(plan['attempt_ids'])} registration attempt(s) deleted.")
        w(f"  {plan['audit_rows'].count()} audit row(s) checked for typed text.")

    # ------------------------------------------------------------------ run

    def handle(self, *args, **options):
        phone, players, invitations, ballots = self._select(options)
        # A ballot that still matches has not been erased (a blanked one no longer matches).
        if (
            not ballots
            and all(_is_erased_player(p) for p in players)
            and all(_is_erased_invitation(i) for i in invitations)
        ):
            self.stdout.write("Already erased; nothing to do.")
            return
        plan = self._plan(phone, players, invitations, ballots)
        if not options["yes"]:
            self._report(plan, "Would erase")
            self.stdout.write("Report only. Run again with --yes to erase (irreversible).")
            return
        with transaction.atomic():
            self._apply(plan)
        self._report(plan, "Erased")

    def _apply(self, plan):
        locked = list(
            Player.objects.select_for_update().filter(pk__in=[p.pk for p in plan["players"]])
        )
        # 1. seats: before the draw the seat goes back to the waitlist (audited withdraw)
        for registration in plan["to_release"]:
            services.withdraw(registration, actor=None)
        # 2. neutral gamer tag, so brackets and print sheets never show the person's tag
        for registration in plan["registrations"]:
            Registration.objects.filter(pk=registration.pk).update(
                game_player_id=neutral_tag(registration.player_id)
            )
        # 3. the people
        for player in locked:
            anonymise_player(player)
        # 4. invitations: scrub, kill the token, revoke what was never used
        for inv in plan["invitations"]:
            for field, value in INVITATION_SCRUB.items():
                setattr(inv, field, value)
            inv.token = new_invite_token()
            if inv.status != Invitation.Status.CHECKED_IN:
                inv.status = Invitation.Status.REVOKED
            inv.save()
        # 4b. votes: identity only; everything the tally and the review use stays
        Ballot.objects.filter(pk__in=[b.pk for b in plan["ballots"]]).update(
            voter_name="", voter_phone="", voter_email=""
        )
        # 5. mail, attempts
        OutboxEmail.objects.filter(pk__in=plan["outbox_delete"]).delete()
        RegistrationAttempt.objects.filter(pk__in=plan["attempt_ids"]).delete()
        # 6. typed text in audit rows, admin history
        n_audit = blank_audit_free_text(plan["audit_rows"])
        ids = {
            Player: [p.pk for p in plan["players"]],
            Registration: [r.pk for r in plan["registrations"]],
            Invitation: [i.pk for i in plan["invitations"]],
        }
        n_history = anonymise_admin_history(list(ids), ids)
        # 7. one audit row, ids and counts only
        audit.record(
            None,
            "person.erase",
            model=Player._meta.label,
            object_id=(
                f"players={len(ids[Player])},invitations={len(ids[Invitation])},"
                f"ballots={len(plan['ballots'])}"
            ),
            after={
                "players": len(ids[Player]),
                "player_ids": ids[Player],
                "registrations": len(ids[Registration]),
                "seats_released": len(plan["to_release"]),
                "kept_in_bracket": len(plan["in_bracket"]),
                "invitations": len(ids[Invitation]),
                "invitation_ids": ids[Invitation],
                "ballots": len(plan["ballots"]),
                "ballot_ids": [b.pk for b in plan["ballots"]],
                "outbox_deleted": len(plan["outbox_delete"]),
                "outbox_kept_shared_address": plan["outbox_kept"],
                "attempts_deleted": len(plan["attempt_ids"]),
                "audit_rows_cleared": n_audit,
                "admin_history_anonymised": n_history,
            },
        )
