"""Registration views (docs/routes.md): choose game -> form -> manage page.

All BYPASS routes (no-store). The manage link is the player's only credential;
wrong tokens get a uniform 404 (no oracle).
"""

import logging

from django.conf import settings
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache

from core import audit, privacy, qr, turnstile
from core.models import Game
from core.phases import Phase, current_phase, require_phase
from core.security import client_ip
from core.staff import printed_at, staff_page
from core.views import phase_closed

from . import abuse, services
from .models import Player, Registration, RegistrationAttempt

log = logging.getLogger(__name__)
Outcome = RegistrationAttempt.Outcome


def _registration_open() -> bool:
    """REGISTRATION phase AND a complete privacy notice (core/privacy.py): personal
    data is never collected under an unfinished notice (audit 2026-11-13, finding 4)."""
    if current_phase() != Phase.REGISTRATION:
        return False
    if not privacy.notice_complete():
        log.warning("registration blocked: %s", privacy.STAFF_MESSAGE)
        return False
    return True


@never_cache
def choose(request):
    if not _registration_open():
        # REGISTRATION phase with an unfinished privacy notice also shows REG_CLOSED.
        not_yet = current_phase() in (Phase.PRE, Phase.VOTE, Phase.PERMITS)
        key = "PHASE_SOON" if not_yet else "REG_CLOSED"
        return render(request, "core/closed.html", {"message_key": key})
    games = Game.objects.filter(status=Game.Status.CONFIRMED)
    rows = [(g, services.seats_left(g)) for g in games]
    return render(request, "registration/choose.html", {"rows": rows})


def _form_page(request, form, game, error_key=None, status=200):
    return render(
        request,
        "registration/form.html",
        {
            "form": form,
            "game": game,
            "error_key": error_key,
            "seats_left": services.seats_left(game),
            # The widget is shown only when the server will actually check it.
            "turnstile_site_key": settings.TURNSTILE_SITE_KEY if settings.TURNSTILE_ENABLED else "",
        },
        status=status,
    )


@never_cache
@require_phase(Phase.REGISTRATION, closed_key="REG_CLOSED")
def register_form(request, slug):
    """GET: the form. POST, cheapest check first (audit 2026-11-13, finding 1):

    1. privacy notice complete (else closed, like any other phase gate)
    2. per-network attempt limits (only VERIFIED attempts count, plus a high ceiling
       on raw attempts — registration/abuse.py, YV-06)   → 429, nothing else evaluated
    3. form valid
    4. per-phone attempt limit (counts only attempts that passed Turnstile — otherwise
       a script could lock out someone else's number), per-client registration caps → 429
    5. Turnstile, verified server-side (fail OR outage → reject, player retries;
       docs/architecture.md: registration never goes to a "held" bucket)
    6. the seat transaction (services.register)

    Every POST leaves one RegistrationAttempt row (hashes only) with its outcome.
    """
    from .forms import RegistrationForm

    if not _registration_open():
        if request.method == "POST":
            # Same themed Arabic page as the GET, with 403 (docs/routes.md).
            return phase_closed(request, "REG_CLOSED", status=403)
        return phase_closed(request, "REG_CLOSED")

    game = get_object_or_404(Game, slug=slug, status=Game.Status.CONFIRMED)

    if request.method != "POST":
        return _form_page(request, RegistrationForm(game=game), game)

    ip_h, ua_h = abuse.client_hashes(request)
    attempt = RegistrationAttempt(ip_hash=ip_h, ua_hash=ua_h, game=game)

    def finish(outcome, error_key, status, form):
        attempt.outcome = outcome
        attempt.save()
        return _form_page(request, form, game, error_key=error_key, status=status)

    form = RegistrationForm(request.POST, game=game)
    if abuse.ip_attempts_exceeded(ip_h):
        return finish(Outcome.LIMITED, "REG_RATE_LIMITED", 429, form)
    if not form.is_valid():
        return finish(Outcome.INVALID, None, 200, form)

    attempt.phone_hash = abuse.phone_hash(form.cleaned_data["phone"])
    if abuse.phone_attempts_exceeded(attempt.phone_hash) or abuse.registrations_exceeded(
        ip_h, ua_h
    ):
        return finish(Outcome.LIMITED, "REG_RATE_LIMITED", 429, form)

    passed = turnstile.verify(request.POST.get("cf-turnstile-response", ""), client_ip(request))
    if passed is not True:  # False = failed, None = Turnstile unreachable: both rejected
        return finish(Outcome.TURNSTILE, "ERR_RETRY", 400, form)

    try:
        registration, raw_token = services.register(
            full_name=form.cleaned_data["full_name"],
            phone=form.cleaned_data["phone"],
            email=form.cleaned_data["email"],
            game=game,
            game_player_id=form.cleaned_data["game_player_id"],
        )
    except services.DuplicateRegistration:
        return finish(Outcome.DUPLICATE, "REG_DUP_TOURNAMENT", 400, form)
    except services.GameFull:
        return finish(Outcome.FULL, "REG_FULL", 400, form)

    attempt.outcome = Outcome.REGISTERED
    attempt.registration = registration
    attempt.save()
    if raw_token:
        return redirect(f"/r/{raw_token}/?new=1")
    # Existing player (same phone, e.g. re-registering after a withdrawal):
    # their original manage link stays valid — we never re-show tokens.
    return render(request, "registration/success_existing.html", {"registration": registration})


def _get_registration_or_404(token: str) -> tuple[Player, Registration]:
    player = Player.objects.filter(manage_token_hash=Player.hash_token(token)).first()
    if player is None:
        raise Http404
    registration = (
        player.registrations.filter(status__in=Registration.ACTIVE).first()
        or player.registrations.order_by("-created_at").first()
    )
    if registration is None:
        raise Http404
    return player, registration


@never_cache
def manage(request, token):
    """Player status page. Available registration..event (docs/routes.md)."""
    phase = current_phase()
    if phase in (Phase.PRE, Phase.VOTE, Phase.PERMITS):
        raise Http404
    player, registration = _get_registration_or_404(token)
    return render(
        request,
        "registration/manage.html",
        {
            "player": player,
            "registration": registration,
            "is_new": request.GET.get("new") == "1",
            "manage_token": token,
            "can_withdraw": (
                phase == Phase.REGISTRATION and registration.status in Registration.ACTIVE
            ),
        },
    )


@never_cache
def badge(request, token):
    """Print-ready entry badge (entry-badges spec 2026-11-24): CONFIRMED players only,
    same phase window as the manage page. The QR carries the single-purpose
    checkin_token — never the manage secret, which door staff must not see."""
    if current_phase() in (Phase.PRE, Phase.VOTE, Phase.PERMITS):
        raise Http404
    player, registration = _get_registration_or_404(token)
    if registration.status != Registration.Status.CONFIRMED:
        raise Http404
    return render(
        request,
        "badges/badge.html",
        {
            "kind": "player",
            "person_name": player.full_name,
            "subtitle": registration.game.name_ar,
            "qr_svg": qr.qr_svg(player.checkin_token),
        },
    )


@never_cache
@require_phase(Phase.REGISTRATION, closed_key="REG_CLOSED")
def withdraw(request, token):
    player, registration = _get_registration_or_404(token)
    if request.method == "POST":
        services.withdraw(registration)
        return render(request, "registration/withdrawn.html")
    return render(
        request,
        "registration/withdraw_confirm.html",
        {"registration": registration, "manage_token": token},
    )


@never_cache
@staff_page("registration.view_player", superuser_only=True)
def staff_print_players(request):
    """Printable confirmed-player lists WITH phone numbers, one A4 page per confirmed game
    (docs/operations.md → Event days: "confirmed-player lists with phones (controlled
    copies, collected after)").

    Personal data, so it is treated exactly like an admin CSV export (core/admin.py
    export_csv_action): superuser-only, never cached, and EVERY view writes an AuditLog
    row. The admin exports cannot replace this page: the Player export has no game and the
    Registration export has no name or phone. NOT phase-gated: printed before day 1."""
    games = list(Game.objects.filter(status=Game.Status.CONFIRMED).order_by("display_order", "pk"))
    registrations = (
        Registration.objects.filter(status=Registration.Status.CONFIRMED, game__in=games)
        .select_related("player")
        .order_by("player__full_name", "pk")  # alphabetical: staff look people up by name
    )
    by_game: dict[int, list[Registration]] = {g.pk: [] for g in games}
    for r in registrations:
        by_game[r.game_id].append(r)

    audit.record(
        request.user,
        "print.players",
        model=Registration._meta.label,
        object_id=f"count={sum(len(rows) for rows in by_game.values())}",
    )
    return render(
        request,
        "staff/print_players.html",
        {
            "sheets": [{"game": g, "rows": by_game[g.pk]} for g in games],
            "printed_at": printed_at(),
        },
    )
