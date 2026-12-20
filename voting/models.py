"""Voting models (docs/data-model.md, docs/voting.md).

One ballot per voter token, enforced by the unique token_hash. Tallies are
computed queries over status=counted — never stored counters.
"""

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower


class Ballot(models.Model):
    class Status(models.TextChoices):
        COUNTED = "counted", "Counted"
        HELD = "held", "Held for review"
        INVALIDATED = "invalidated", "Invalidated"

    # HMAC of the voter token — the one-ballot-per-browser rule (unique).
    token_hash = models.CharField(max_length=64, unique=True)
    # Voter identity (vote definition 2026-12-16: one vote per person). The form
    # normalizes before these are stored: phone to +9665XXXXXXXX (registration's
    # normalize_phone), email to the IDNA/lower-case domain spelling (same as /attend/).
    # Blank on ballots cast before this change and after purge_pii.
    voter_name = models.CharField(max_length=120, blank=True)
    voter_phone = models.CharField(max_length=20, blank=True)
    voter_email = models.EmailField(max_length=254, blank=True)
    # Team question (2026-12-16): asked on every ballot. NULL = the ballot predates
    # the question; team_size (2–5) only when has_team is True.
    # Not personal data: purge_pii leaves both (they feed the organisers' planning).
    has_team = models.BooleanField(null=True, blank=True)
    team_size = models.PositiveSmallIntegerField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.COUNTED)
    turnstile_passed = models.BooleanField(default=False)
    # HMAC hashes only; raw IP/UA are never stored (CLAUDE.md hard rule 7).
    ip_hash = models.CharField(max_length=64, db_index=True)
    ua_hash = models.CharField(max_length=64)
    # 32-bit ASNs exceed PostgreSQL's integer, hence BigInteger (YV-39).
    asn = models.PositiveBigIntegerField(null=True, blank=True)
    # Coarse heuristics for review; stripped 14 days after close (docs/voting.md).
    signals = models.JSONField(null=True, blank=True)
    held_reason = models.CharField(max_length=40, blank=True)
    invalidated_reason = models.CharField(max_length=40, blank=True)
    invalidated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            # One vote per person: a second LIVE, SOLVED ballot with the same email or the
            # same phone is refused at the database, so a race cannot slip a duplicate
            # through (same pattern as the one-per-token unique above).
            # Only ballots that passed Turnstile and are not invalidated take the slot
            # (security review 2026-12-16): the identity is typed, not verified, so anyone
            # can submit someone else's phone and email. If an unsolved (HELD) ballot or an
            # invalidated one kept the slot, a squatter would lock the real person out for
            # good and invalidating the squatter would not free it. A solved ballot HELD for
            # another reason (datacenter, burst) is still live and still blocks.
            # Unsolved ballots are not covered here, so two other places keep "at most one
            # COUNTED ballot per phone and per email" true, both under services.lock_identity:
            # BallotAdmin._bulk refuses to count a ballot next to a counted one with the
            # same identity, and cast_ballot stores a solved ballot HELD (identity_counted)
            # when staff already counted an unsolved ballot with its identity.
            # Blanks are exempt: pre-change ballots and purged rows must not collide with
            # each other.
            # Lower(): the email's local part is stored as typed but compared without
            # case; the domain is already IDNA/lower-cased by the form.
            models.UniqueConstraint(
                Lower("voter_email"),
                name="uniq_ballot_voter_email",
                condition=~Q(voter_email="") & Q(turnstile_passed=True) & ~Q(status="invalidated"),
            ),
            models.UniqueConstraint(
                "voter_phone",
                name="uniq_ballot_voter_phone",
                condition=~Q(voter_phone="") & Q(turnstile_passed=True) & ~Q(status="invalidated"),
            ),
        ]

    def __str__(self):
        return f"ballot {self.pk} [{self.status}]"


class BallotChoice(models.Model):
    ballot = models.ForeignKey(Ballot, on_delete=models.CASCADE, related_name="choices")
    game = models.ForeignKey("core.Game", on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["ballot", "game"], name="uniq_ballot_game"),
        ]

    def __str__(self):
        return f"ballot {self.ballot_id} -> game {self.game_id}"
