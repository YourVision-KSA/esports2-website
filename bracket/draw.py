"""Bracket draw (docs/data-model.md): random, seedable, logged. Builds the full
single-elimination tree (R16→final) and feeds R1 from confirmed registrations.
Byes (fewer than 16 players) become forfeit wins that propagate immediately; with
fewer than 8 players some matches can never have a player and are skipped (see
services.void_match_ids)."""

import random
import secrets

from django.db import transaction

from core import audit
from core.models import Game
from registration.models import Registration

from .models import Match
from .services import _propagate

ROUNDS = {1: 8, 2: 4, 3: 2, 4: 1}  # round -> number of matches


@transaction.atomic
def draw(game: Game, seed: int | None = None, actor=None) -> list[Match]:
    """Create the 15-match tree for `game`. Refuses if matches already exist, and with
    fewer than 2 confirmed players (0 or 1 cannot produce a champion) or more than the
    game's seats."""
    if game.matches.exists():
        raise ValueError(f"{game.slug}: bracket already drawn")

    players = list(
        Registration.objects.filter(game=game, status=Registration.Status.CONFIRMED).order_by("id")
    )
    if not 2 <= len(players) <= game.seats:
        raise ValueError(
            f"{game.slug}: need 2..{game.seats} confirmed players, have {len(players)}"
        )

    # No seed given → pick one and RECORD it, so the shuffle can be reproduced if the
    # draw is disputed (audit 2026-11-13: seed=None was logged and lost).
    if seed is None:
        seed = secrets.randbits(63)
    rng = random.Random(seed)
    rng.shuffle(players)

    # Build the tree from the final backwards so next_match links exist.
    by_round: dict[int, list[Match]] = {}
    for rnd in sorted(ROUNDS, reverse=True):
        by_round[rnd] = [
            Match.objects.create(game=game, round=rnd, slot=slot)
            for slot in range(1, ROUNDS[rnd] + 1)
        ]
    for rnd in (1, 2, 3):
        for match in by_round[rnd]:
            match.next_match = by_round[rnd + 1][(match.slot - 1) // 2]
            match.next_slot = 1 if match.slot % 2 == 1 else 2
            match.save(update_fields=["next_match", "next_slot"])

    # Feed round 1. Seats are filled in a "spread" order so that, with fewer than 16
    # players, lone players (byes) land in different quarters and halves of the tree
    # instead of piling up on one side: with 4 players every quarter-final has one player
    # and the semi-finals and final are real matches. The first 8 players take the
    # player1 seats, the rest the player2 seats. With fewer than 8 players some round-1
    # matches stay completely empty ("void", see services.void_match_ids).
    slot_order = [1, 5, 3, 7, 2, 6, 4, 8]
    p1_seats: dict[int, object] = {}
    p2_seats: dict[int, object] = {}
    for idx, player in enumerate(players):
        if idx < 8:
            p1_seats[slot_order[idx]] = player
        else:
            p2_seats[slot_order[idx - 8]] = player
    # Pass 1: save every round-1 match with its players. This must finish BEFORE any
    # winner is propagated, because deciding whether a later match is a bye looks at
    # which round-1 matches are empty.
    for match in by_round[1]:
        match.player1 = p1_seats.get(match.slot)
        match.player2 = p2_seats.get(match.slot)
        match.save(update_fields=["player1", "player2"])
    # Pass 2: a match with exactly one player is a forfeit win for that player.
    for match in by_round[1]:
        lone = match.player1 or match.player2
        if lone and not (match.player1 and match.player2):
            match.winner, match.status = lone, Match.Status.FORFEIT
            match.save(update_fields=["winner", "status"])
            _propagate(match, lone)

    audit.record(
        actor,
        "bracket.draw",
        model="core.Game",
        object_id=game.slug,
        after={"seed": seed, "players": len(players)},
    )
    return [m for matches in by_round.values() for m in matches]
