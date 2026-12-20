"""Ballot casting and classification (docs/voting.md).

Classification sets status counted/held with cheap synchronous checks only.
HELD is a review bucket, not a rejection: the voter sees the same success page.
"""

import hashlib
import logging
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Value
from django.db.models.functions import Lower
from django.utils import timezone

from core.models import Game
from core.security import hmac_hash, network_hash, token_hash

from .asns import DATACENTER_ASNS
from .models import Ballot, BallotChoice

log = logging.getLogger(__name__)


class AlreadyVoted(Exception):
    pass


class InvalidChoices(Exception):
    pass


def validate_choices(choice_ids: list[int]) -> list[Game]:
    """The ballot's games, or InvalidChoices: exact count, all candidate games
    (docs/voting.md flow step 2b). The view calls this BEFORE it spends the visitor's
    Turnstile token; cast_ballot calls it again so the rule holds for any caller."""
    games = list(Game.objects.filter(pk__in=choice_ids, status=Game.Status.CANDIDATE))
    if (
        len(set(choice_ids)) != settings.CHOICES_PER_BALLOT
        or len(games) != settings.CHOICES_PER_BALLOT
    ):
        raise InvalidChoices
    return games


def unsolved_ceiling_reached(ip_hash: str, now=None) -> bool:
    """True when this network has already stored VOTE_UNSOLVED_PER_NETWORK_HOUR ballots
    in the last hour that did NOT pass Turnstile. Such ballots are HELD and excluded from
    the burst counts (see classify), so without this ceiling nothing limited how many a
    visitor who never solves the challenge could store (security review 2026-12-15).

    Counted in the database like the other vote limits (plain count on the indexed
    ip_hash column, exact, shared by every instance). Call it inside cast_ballot's
    transaction after the per-network lock, so parallel posts cannot all slip under it."""
    now = now or timezone.now()
    unsolved = Ballot.objects.filter(
        ip_hash=ip_hash, turnstile_passed=False, created_at__gte=now - timedelta(hours=1)
    )
    return unsolved.count() >= settings.VOTE_UNSOLVED_PER_NETWORK_HOUR


def has_counted_twin(*, phone: str, email: str, exclude_pk: int | None = None) -> bool:
    """True when ANOTHER ballot with status counted has this phone or this email.

    The unique constraints (voting/models.py) cover only solved, live ballots, so they
    cannot stop two COUNTED ballots on one identity when one of them is unsolved (staff
    counted a held unsolved ballot, or a real voter arrives after that). Two callers
    close that gap: BallotAdmin counts a ballot only when this is False, and cast_ballot
    stores a new solved ballot HELD instead of counted when this is True.

    Compares exactly as the constraints do: phone as stored, email through Lower() in
    the database (Python's .lower() and __iexact, which uses UPPER, disagree with Lower
    on some characters). A blank phone or email never matches.

    A counted SOLVED twin makes cast_ballot's insert fail on the constraint, so the voter
    still gets AlreadyVoted; the HELD status only ever lands on a ballot whose counted
    twin is unsolved."""
    others = Ballot.objects.filter(status=Ballot.Status.COUNTED)
    if exclude_pk is not None:
        others = others.exclude(pk=exclude_pk)
    if phone and others.filter(voter_phone=phone).exists():
        return True
    if email:
        return (
            others.annotate(email_lower=Lower("voter_email"))
            .filter(email_lower=Lower(Value(email)))
            .exists()
        )
    return False


def classify(
    *, turnstile_ok: bool | None, asn: int | None, ip_hash: str, ua_hash: str, now=None
) -> tuple[str, str]:
    """Return (status, held_reason). Order per docs/voting.md: cheapest first.

    The burst counts include only ballots that PASSED Turnstile (security assessment
    2026-11-19, YV-34): a ballot without a solved challenge is already HELD for that
    reason, and if it counted here, five token-less POSTs from the campus NAT would push
    every real voter on that network into HELD for an hour.

    Call it inside cast_ballot's transaction, after the per-network lock (YV-35)."""
    now = now or timezone.now()
    if turnstile_ok is not True:
        return Ballot.Status.HELD, "turnstile"
    if asn and asn in DATACENTER_ASNS:
        return Ballot.Status.HELD, "datacenter"
    verified = Ballot.objects.filter(ip_hash=ip_hash, turnstile_passed=True)
    hour_ago = now - timedelta(hours=1)
    if verified.filter(created_at__gte=hour_ago).count() >= settings.VOTE_IP_HOURLY_LIMIT:
        return Ballot.Status.HELD, "ip_burst"
    ten_min_ago = now - timedelta(minutes=10)
    if (
        verified.filter(ua_hash=ua_hash, created_at__gte=ten_min_ago).count()
        >= settings.VOTE_UA_IP_10MIN_LIMIT
    ):
        return Ballot.Status.HELD, "ua_burst"
    return Ballot.Status.COUNTED, ""


# First key of the two-key advisory lock: a fixed namespace, so these locks can never
# collide with another feature's advisory locks.
_VOTE_LOCK_NAMESPACE = 0x766F7465  # "vote"


def _lock_network(ip_hash: str) -> None:
    """Serialise classify-then-insert per client network until the transaction ends
    (security assessment 2026-11-19, YV-35). Without it, parallel ballots from one
    network all counted the same "before" number and all passed the burst limit.
    pg_advisory_xact_lock releases itself at COMMIT/ROLLBACK; the second key is 28 bits
    of the network hash (a rare collision only makes two networks wait for each other)."""
    from django.db import connection

    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT pg_advisory_xact_lock(%s, %s)",
            [_VOTE_LOCK_NAMESPACE, int(ip_hash[:7], 16)],
        )


# Namespace of the per-identity advisory locks: distinct from _VOTE_LOCK_NAMESPACE, so an
# identity key can never collide with a network key.
_IDENTITY_LOCK_NAMESPACE = 0x69647479  # "idty"


def _identity_lock_key(kind: str, value: str) -> int:
    """A stable signed 32-bit key for one phone or one (lower-cased) email. hashlib, not
    hash(): Python's hash() of a str changes per process, and every worker must derive the
    same key for the same person."""
    digest = hashlib.sha256(f"{kind}\0{value}".encode()).digest()
    return int.from_bytes(digest[:4], "big", signed=True)


def lock_identity(phone: str, email: str) -> None:
    """Serialise everything that decides who holds a person's phone and email, until the
    transaction ends (pg_advisory_xact_lock; call it inside transaction.atomic()).

    Why: has_counted_twin() reads, then a writer counts. Without a lock, staff counting an
    unsolved ballot and the real voter's solved ballot (or two staff, or two voters on
    different networks) could each see "no counted twin" and both become counted. Every
    path that can create or move a COUNTED ballot takes this lock first, then runs the
    twin check, then writes: cast_ballot and BallotAdmin._bulk. That is what makes "at most
    one counted ballot per phone and per email" true.

    The email key comes from the database's own lower() (the unique index compares
    Lower(email), so Python's .lower() could disagree on a few characters and leave two
    spellings with two locks). A blank phone or email takes no lock. A rare hash collision
    only makes two different people wait for each other.

    Deadlock: a transaction takes at most these two locks (one phone key, one email key),
    always in ascending key order, so any two transactions that need both take them in the
    same order and cannot wait on each other in a circle (this also covers a phone key
    that happens to equal someone else's email key). cast_ballot takes the network lock
    BEFORE these and no path takes a network lock while holding one of these, so the
    network -> identity order is global too."""
    from django.db import connection

    keys = set()
    with connection.cursor() as cursor:
        if phone:
            keys.add(_identity_lock_key("phone", phone))
        if email:
            cursor.execute("SELECT lower(%s)", [email])
            keys.add(_identity_lock_key("email", cursor.fetchone()[0]))
        for key in sorted(keys):
            cursor.execute("SELECT pg_advisory_xact_lock(%s, %s)", [_IDENTITY_LOCK_NAMESPACE, key])


def cast_ballot(
    *,
    voter_token: str,
    choice_ids: list[int],
    turnstile_ok: bool | None,
    ip: str,
    ua: str,
    asn: int | None = None,
    voter_name: str = "",
    voter_phone: str = "",
    voter_email: str = "",
    has_team: bool | None = None,
    team_size: int | None = None,
) -> Ballot | None:
    """Create the ballot + choices atomically. Raises AlreadyVoted on a duplicate
    token, email or phone (each unique constraint turns the race into an
    IntegrityError). voter_phone/voter_email arrive already normalized by VoterForm —
    the constraints compare the stored values, so an unnormalized caller would
    reopen the one-vote-per-person rule.

    Returns None when nothing was stored because the network is over its ceiling of
    unsolved ballots (unsolved_ceiling_reached); the caller shows the usual success page."""
    games = validate_choices(choice_ids)  # docs/voting.md 2b

    # ip_hash is the HMAC of the client NETWORK (IPv4 address / IPv6 /64), so rotating
    # IPv6 addresses inside one line does not dodge the burst limits (YV-07).
    ip_h, ua_h = network_hash(ip), hmac_hash(ua)
    try:
        with transaction.atomic():
            # Lock, THEN count, THEN insert — all in one transaction (YV-35). Under READ
            # COMMITTED each count sees every ballot committed by an earlier lock holder.
            _lock_network(ip_h)
            if turnstile_ok is not True and unsolved_ceiling_reached(ip_h):
                log.warning("vote: unsolved-ballot ceiling reached, ballot not stored")
                return None
            if turnstile_ok is True:
                # Before the twin check below and the insert (a solved ballot can become
                # counted). Unsolved ballots are always held and never count, so they
                # skip it and a squatter cannot make real voters queue on a lock.
                lock_identity(voter_phone, voter_email)
            status, held_reason = classify(
                turnstile_ok=turnstile_ok, asn=asn, ip_hash=ip_h, ua_hash=ua_h
            )
            if status == Ballot.Status.COUNTED and has_counted_twin(
                phone=voter_phone, email=voter_email
            ):
                # Staff counted an unsolved ballot with this phone or email (the unique
                # constraints ignore unsolved ballots), so counting this one would put
                # two counted ballots on one person. Hold it for staff; the voter still
                # sees the normal success page.
                status, held_reason = Ballot.Status.HELD, "identity_counted"
            ballot = Ballot.objects.create(
                token_hash=token_hash(voter_token),
                voter_name=voter_name,
                voter_phone=voter_phone,
                voter_email=voter_email,
                has_team=has_team,
                team_size=team_size,
                status=status,
                held_reason=held_reason,
                turnstile_passed=turnstile_ok is True,
                ip_hash=ip_h,
                ua_hash=ua_h,
                asn=asn,
                signals={"held_reason": held_reason} if held_reason else None,
            )
            BallotChoice.objects.bulk_create(
                BallotChoice(ballot=ballot, game=game) for game in games
            )
    except IntegrityError as exc:
        raise AlreadyVoted from exc
    return ballot


def tally() -> dict:
    """Counted totals per game + held count. Computed, never stored."""
    from django.db.models import Count

    counted = (
        BallotChoice.objects.filter(ballot__status=Ballot.Status.COUNTED)
        .values("game__slug", "game__name_ar")
        .annotate(votes=Count("id"))
        .order_by("-votes")
    )
    return {
        "choices": list(counted),
        "counted": Ballot.objects.filter(status=Ballot.Status.COUNTED).count(),
        "held": Ballot.objects.filter(status=Ballot.Status.HELD).count(),
        "invalidated": Ballot.objects.filter(status=Ballot.Status.INVALIDATED).count(),
    }
