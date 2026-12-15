"""Bracket views (docs/routes.md): public pages (cached 30s), the ONLY JSON
endpoint (cached 10s), and the referee results page (staff, BYPASS).

Public display uses gamer tags (game_player_id), never real names.
"""

from urllib.parse import urlencode

from django.core.exceptions import ValidationError
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import cache_control, never_cache

from core.models import Game
from core.phases import Phase, current_phase
from core.staff import printed_at, staff_page

from . import services, tree
from .models import Match
from .services import void_match_ids


def _event_visible() -> bool:
    return current_phase() in (Phase.EVENT, Phase.ARCHIVE)


def _tag(registration) -> str | None:
    return registration.game_player_id if registration else None


@cache_control(public=True, max_age=30, s_maxage=30)
def overview(request):
    if not _event_visible():
        return render(request, "core/closed.html", {"message_key": "PHASE_SOON"})
    games = Game.objects.filter(status=Game.Status.CONFIRMED)
    return render(request, "bracket/overview.html", {"games": games})


@cache_control(public=True, max_age=30, s_maxage=30)
def detail(request, slug):
    """One game's bracket as a mirrored tree (bracket/tree.py). Complete without JS;
    static/js/bracket-live.js keeps it current during the event."""
    if not _event_visible():
        return render(request, "core/closed.html", {"message_key": "PHASE_SOON"})
    from core.content import CONTENT
    from core.templatetags.ui import accent

    game = get_object_or_404(Game, slug=slug, status=Game.Status.CONFIRMED)
    matches = list(
        game.matches.select_related("player1", "player2", "winner").order_by("round", "slot")
    )
    final = next((m for m in matches if m.round == tree.FINAL_ROUND), None)
    champion = _tag(final.winner) if final and final.winner else None
    confirmed = list(
        Game.objects.filter(status=Game.Status.CONFIRMED)
        .order_by("display_order", "pk")
        .values_list("pk", flat=True)
    )
    players = len({p for m in matches for p in (m.player1_id, m.player2_id) if p})
    meta = (
        CONTENT["BRACKET_META"]
        .replace("{players}", str(players))
        .replace("{matches}", str(len(matches) - len(void_match_ids(matches))))
    )
    return render(
        request,
        "bracket/detail.html",
        {
            "game": game,
            "columns": tree.build(matches),
            "champion": champion,
            "meta": meta,
            "theme": accent(confirmed.index(game.pk) if game.pk in confirmed else 0),
        },
    )


@cache_control(public=True, max_age=10, s_maxage=10)
def api_bracket(request, slug):
    """Flat match list for polling (docs/routes.md). Gamer tags only — no PII."""
    if not _event_visible():
        return JsonResponse({"matches": []})
    game = get_object_or_404(Game, slug=slug, status=Game.Status.CONFIRMED)
    matches = [
        {
            "round": m.round,
            "slot": m.slot,
            "p1": _tag(m.player1),
            "p2": _tag(m.player2),
            "winner": _tag(m.winner),
            "score": m.score_text,
            "status": m.status,
        }
        for m in game.matches.select_related("player1", "player2", "winner").order_by(
            "round", "slot"
        )
    ]
    return JsonResponse({"game": game.slug, "matches": matches})


SCORE_MAX = Match._meta.get_field("score_text").max_length


@never_cache
@staff_page("bracket.change_match")
def staff_results(request):
    """Mobile-friendly result entry for referees (docs/routes.md /staff/results/).

    GET lists playable matches (both players known, still pending), optionally filtered
    by ?game=<slug>. POST enters one result through services.enter_result (locked,
    audited) and redirects back (POST/redirect/GET) with a confirmation message."""
    from django.contrib import messages

    from core.content import CONTENT

    game_slug = request.GET.get("game") or request.POST.get("game") or ""
    back = redirect(request.path + (f"?{urlencode({'game': game_slug})}" if game_slug else ""))

    if request.method == "POST":
        match_id = request.POST.get("match_id", "")
        # A hand-made POST can send anything: "abc" used to reach int() inside the ORM
        # and was a 500 (security review 2026-12-15). Not a plain number = the same
        # "could not save" message as a stale form; a well-formed id that does not exist
        # stays a 404.
        if not (match_id.isascii() and match_id.isdecimal() and len(match_id) <= 9):
            messages.error(request, CONTENT["STAFF_ERR_SAVE"])
            return back
        match = get_object_or_404(Match, pk=int(match_id))
        participants = {str(match.player1_id): match.player1, str(match.player2_id): match.player2}
        winner = participants.get(request.POST.get("winner_id", ""))
        if winner is None:
            messages.error(request, CONTENT["STAFF_ERR_WINNER"])
            return back
        try:
            services.enter_result(
                match, winner, request.POST.get("score", "").strip()[:SCORE_MAX], actor=request.user
            )
        except ValidationError:
            # e.g. the match was entered meanwhile from another phone (match no longer pending)
            messages.error(request, CONTENT["STAFF_ERR_SAVE"])
            return back
        messages.success(
            request, CONTENT["STAFF_RESULT_SAVED"].replace("{winner}", winner.game_player_id)
        )
        return back

    pending = _pending()
    games = Game.objects.filter(status=Game.Status.CONFIRMED).order_by("display_order")
    counts = {g.slug: 0 for g in games}
    for m in pending:
        counts[m.game.slug] = counts.get(m.game.slug, 0) + 1
    if game_slug:
        pending = [m for m in pending if m.game.slug == game_slug]
    matches = [
        {
            "obj": m,
            "round_name": CONTENT["ROUND_NAMES"].get(m.round, f"R{m.round}"),
            "label": CONTENT["STAFF_MATCH"].replace("{n}", str(m.slot)),
        }
        for m in pending
    ]
    return render(
        request,
        "staff/results.html",
        {
            "matches": matches,
            "games": [(g, counts.get(g.slug, 0)) for g in games],
            "active_game": game_slug,
            "total_pending": sum(counts.values()),
        },
    )


def _pending():
    return list(
        Match.objects.filter(
            status=Match.Status.PENDING, player1__isnull=False, player2__isnull=False
        )
        .select_related("game", "player1", "player2")
        .order_by("game__display_order", "round", "slot")
    )


@never_cache
@staff_page("bracket.view_match")
def staff_print_bracket(request):
    """Printable bracket sheets, one A4-landscape page per confirmed game
    (docs/operations.md → Event days: "print before day 1 … paper is the master record").

    NOT phase-gated, unlike /bracket/<slug>/: staff print the sheets BEFORE day 1, while
    the public pages still say "soon". The sheets show only what the public bracket shows
    (gamer tags, scores), so referees may print them too and no audit row is written.
    Door staff lack bracket.view_match and get 403. Optional ?game=<slug> prints one game.
    """
    all_games = list(
        Game.objects.filter(status=Game.Status.CONFIRMED).order_by("display_order", "pk")
    )
    game_slug = request.GET.get("game", "")
    games = [g for g in all_games if g.slug == game_slug] if game_slug else all_games
    if not games and game_slug:
        raise Http404

    # One query for every game's matches, grouped by game afterwards.
    matches_by_game: dict[int, list[Match]] = {}
    for m in Match.objects.filter(game__in=games).select_related("player1", "player2", "winner"):
        matches_by_game.setdefault(m.game_id, []).append(m)

    sheets = []
    for g in games:
        matches = matches_by_game.get(g.pk)
        # No matches yet = no draw yet: the sheet says so instead of printing an empty tree.
        sheets.append({"game": g, "columns": tree.build(matches) if matches else None})
    return render(
        request,
        "staff/print_bracket.html",
        {
            "sheets": sheets,
            "printed_at": printed_at(),
            "games": all_games,  # tabs to print one game only (screen only)
            "active_game": game_slug,
        },
    )
