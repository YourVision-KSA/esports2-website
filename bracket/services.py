"""Result entry and correction (docs/data-model.md). Both are transactions with
row locks and audit records; the winner advances into the next match's slot."""

from django.core.exceptions import ValidationError
from django.db import transaction

from core import audit

from .models import Match


class CorrectionBlocked(Exception):
    """Downstream match already played — manual admin intervention required."""


def void_match_ids(matches: list[Match]) -> set[int]:
    """Ids of matches that can NEVER have a player (pure: works on a list, no queries).

    The draw can leave a round-of-16 match with no players at all (fewer than 8 players).
    Such a match is "void": it never gets a winner. A later match whose two feeders are
    both void is void too. No column or migration is needed: this is derived from the
    players dealt at draw time (round 1) and the tree links, which never change."""
    feeders: dict[int, list[Match]] = {}
    for m in matches:
        if m.next_match_id:
            feeders.setdefault(m.next_match_id, []).append(m)
    void: set[int] = set()
    for m in sorted(matches, key=lambda m: m.round):  # earlier rounds first
        if m.round == 1:
            if not m.player1_id and not m.player2_id:
                void.add(m.pk)
        elif all(f.pk in void for f in feeders.get(m.pk, [])):
            void.add(m.pk)
    return void


def _is_bye(match: Match, matches: list[Match], void: set[int]) -> bool:
    """A bye match has exactly one live side: a feeder on one side is void, so the
    other side's player advances by forfeit as soon as that player is known."""
    if match.round == 1 or match.pk in void:
        return False
    feeding = [f for f in matches if f.next_match_id == match.pk]
    return any(f.pk in void for f in feeding)


def _propagate(match: Match, registration) -> list[int]:
    """Put `registration` into the next match; if that match is a bye, it is won by
    forfeit right away and the winner moves on again. Returns the ids of matches
    resolved automatically this way (for the audit record)."""
    if not match.next_match_id:
        return []
    nxt = Match.objects.select_for_update().get(pk=match.next_match_id)
    field = "player1" if match.next_slot == 1 else "player2"
    all_matches = list(Match.objects.filter(game_id=nxt.game_id))
    is_bye = _is_bye(nxt, all_matches, void_match_ids(all_matches))
    # A winner may only be written into a match that has not been played. A bye match is
    # `forfeit` by design and is rewritten when a correction changes who advances; any other
    # match that is not pending already has a result, and overwriting a slot there would
    # change a finished match (security review 2026-12-15).
    if nxt.status != Match.Status.PENDING and not is_bye:
        raise ValidationError("next match is already decided")
    setattr(nxt, field, registration)
    if not is_bye:
        nxt.save(update_fields=[field])
        return []
    nxt.winner, nxt.status = registration, Match.Status.FORFEIT
    nxt.save(update_fields=[field, "winner", "status"])
    return [nxt.pk, *_propagate(nxt, registration)]


def _first_played_downstream(match: Match) -> Match | None:
    """The next match that is a real match, skipping byes (auto forfeits)."""
    all_matches = list(Match.objects.filter(game_id=match.game_id))
    void = void_match_ids(all_matches)
    by_id = {m.pk: m for m in all_matches}
    nxt = by_id.get(match.next_match_id)
    while nxt is not None and _is_bye(nxt, all_matches, void):
        nxt = by_id.get(nxt.next_match_id)
    return nxt


def enter_result(match: Match, winner, score_text: str, actor) -> Match:
    """Record a result on a pending match and advance the winner."""
    with transaction.atomic():
        match = Match.objects.select_for_update().get(pk=match.pk)
        if match.status != Match.Status.PENDING:
            raise ValidationError("match is not pending")
        # A referee only records a match that has both players. Byes are resolved by the
        # draw / _propagate (forfeit), never by a referee: a pending match with an empty
        # side is waiting for a feeder (or is void), so a hand-made POST must not finish it.
        if not (match.player1_id and match.player2_id):
            raise ValidationError("match does not have both players yet")
        if winner.pk not in (match.player1_id, match.player2_id):
            raise ValidationError("winner must be one of the participants")
        before = {"winner": match.winner_id, "score": match.score_text, "status": match.status}
        match.winner = winner
        match.score_text = score_text
        match.status = Match.Status.DONE
        match.save()
        after = {"winner": winner.pk, "score": score_text, "status": "done"}
        auto = _propagate(match, winner)
        if auto:
            after["auto_forfeits"] = auto  # byes this result resolved further up the tree
        audit.record(actor, "result.enter", match, before=before, after=after)
    return match


def correct_result(match: Match, new_winner, score_text: str, actor) -> Match:
    """Admin-only correction. Allowed only while the downstream match is still
    pending; otherwise refuse and log the attempt (docs/data-model.md)."""
    blocked = False
    with transaction.atomic():
        match = Match.objects.select_for_update().get(pk=match.pk)
        if match.status == Match.Status.PENDING:
            raise ValidationError("match has no result to correct")
        if new_winner.pk not in (match.player1_id, match.player2_id):
            raise ValidationError("winner must be one of the participants")
        # Byes (auto forfeits) are not "played": look past them to the first real match.
        nxt = _first_played_downstream(match)
        if nxt is not None:
            nxt = Match.objects.select_for_update().get(pk=nxt.pk)
            if nxt.status != Match.Status.PENDING:
                blocked = True
    if blocked:
        # Logged OUTSIDE the atomic block so the record survives the refusal.
        audit.record(
            actor, "result.correct_blocked", match, after={"attempted_winner": new_winner.pk}
        )
        raise CorrectionBlocked
    with transaction.atomic():
        match = Match.objects.select_for_update().get(pk=match.pk)
        before = {"winner": match.winner_id, "score": match.score_text}
        match.winner = new_winner
        match.score_text = score_text
        match.save()
        after = {"winner": new_winner.pk, "score": score_text}
        auto = _propagate(match, new_winner)
        if auto:
            after["auto_forfeits"] = auto
        audit.record(actor, "result.correct", match, before=before, after=after)
    return match
