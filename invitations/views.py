"""Invitation views: the public guest page (uniform 404 for unknown/revoked
tokens — no validity oracle), self-service attendance registration (/attend/),
and the door-staff check-in page."""

import logging
from urllib.parse import quote

from django.conf import settings
from django.db.models import Q
from django.http import Http404
from django.shortcuts import render
from django.views.decorators.cache import never_cache

from core import audit, privacy, qr, turnstile
from core.phases import Phase, require_phase
from core.security import client_ip, is_token
from core.staff import printed_at, staff_page
from core.views import phase_closed

from . import services
from .models import Invitation

log = logging.getLogger(__name__)


@never_cache
def invite(request, token):
    invitation = Invitation.objects.filter(
        token=token,
        status__in=[
            Invitation.Status.CREATED,
            Invitation.Status.SENT,
            Invitation.Status.CHECKED_IN,
        ],
    ).first()
    if invitation is None:
        raise Http404  # unknown and revoked look identical (docs/routes.md)
    from core.content import CONTENT

    return render(
        request,
        "invitations/invite.html",
        {
            "invitation": invitation,
            # Visitors and booth exhibitors get an entry pass worded for their kind, not
            # the VIP invitation (review 2026-12-13).
            "kind_label": CONTENT["INVITE_KIND"][invitation.kind],
            "qr_svg": qr.qr_svg(invitation.invite_url()),
        },
    )


@never_cache
def invite_badge(request, token):
    """Print-ready VIP badge (entry-badges spec 2026-11-24). Same validity rules as
    the invite page; the QR data stays the invite URL the door scanner already reads."""
    invitation = Invitation.objects.filter(
        token=token,
        status__in=[
            Invitation.Status.CREATED,
            Invitation.Status.SENT,
            Invitation.Status.CHECKED_IN,
        ],
    ).first()
    if invitation is None:
        raise Http404  # unknown and revoked look identical (docs/routes.md)
    return render(
        request,
        "badges/badge.html",
        {
            # "vip" / "visitor" / "booth" — the template maps each to its Arabic label
            # and accent colour (attendance-badges spec 2026-12-09).
            "kind": invitation.kind,
            "person_name": invitation.guest_name,
            "subtitle": invitation.organization,
            "qr_svg": qr.qr_svg(invitation.invite_url()),
        },
    )


def _attend_form_page(request, form, status=200, error_key=None):
    return render(
        request,
        "invitations/attend.html",
        {
            "form": form,
            "error_key": error_key,
            # The widget is shown only when the server will actually check it.
            "turnstile_site_key": settings.TURNSTILE_SITE_KEY if settings.TURNSTILE_ENABLED else "",
        },
        status=status,
    )


@never_cache
@require_phase(Phase.REGISTRATION, Phase.EVENT, closed_key="ATTEND_CLOSED")
def attend(request):
    """Self-service attendance registration (attendance-badges spec 2026-12-09):
    visitors and booth exhibitors register and get a printable QR badge.

    POST protections, in order (reviews 2026-12-09 and 2026-12-13; lighter than
    tournament registration on purpose — there is no seat race here):

    1. privacy notice complete before any personal data is collected
       (audit 2026-11-13, finding 4)
    2. form valid
    3. Turnstile, verified server-side (fail OR outage → reject, visitor retries;
       nothing is ever held)
    4. per-network ceiling (invitations/abuse.py) → 429. Counted only for POSTs that
       passed Turnstile, so junk posts cannot use up the budget a whole venue NAT
       shares; unverified floods are Turnstile's and the Cloudflare rule's job.
    5. daily ceilings (invitations/abuse.py, team audit 2026-12-09), also counted only
       after Turnstile: per phone (stops one number being replayed all day) and per
       network (caps how many badge rows one network can mint per day) → 429
    6. services.register_attendee: the DB constraint caps rows per phone; per address,
       active badges are capped (ATTEND_PER_EMAIL) and badge emails throttled
       (RESEND_WINDOW, ATTEND_EMAILS_PER_ADDRESS, ATTEND_EMAILS_PER_ADDRESS_DAY)

    The success page shows the badge link ONCE, on creation, to the person who just
    typed their own data. A repeat registration shows one neutral message whether or
    not a re-send happened, and only ever emails the stored address.
    """
    from . import abuse
    from .forms import AttendanceForm

    if not privacy.notice_complete():
        log.warning("attendance blocked: %s", privacy.STAFF_MESSAGE)
        status = 403 if request.method == "POST" else 200
        return phase_closed(request, "ATTEND_CLOSED", status=status)

    if request.method != "POST":
        return _attend_form_page(request, AttendanceForm())

    form = AttendanceForm(request.POST)
    if not form.is_valid():
        return _attend_form_page(request, form)

    passed = turnstile.verify(request.POST.get("cf-turnstile-response", ""), client_ip(request))
    if passed is not True:  # False = failed, None = Turnstile unreachable: both rejected
        return _attend_form_page(request, form, status=400, error_key="ERR_RETRY")

    if not abuse.attend_allowed(request):
        return _attend_form_page(request, form, status=429, error_key="REG_RATE_LIMITED")

    # The 429 is the same generic rate-limit page as above either way: it must not
    # reveal whether the probed number is registered (team audit 2026-12-09).
    if not abuse.phone_allowed(form.cleaned_data["phone"]) or not abuse.creation_allowed(request):
        return _attend_form_page(request, form, status=429, error_key="REG_RATE_LIMITED")

    try:
        invitation, created, emailed = services.register_attendee(
            kind=form.cleaned_data["kind"],
            full_name=form.cleaned_data["full_name"],
            phone=form.cleaned_data["phone"],
            email=form.cleaned_data["email"],
            organization=form.cleaned_data["organization"],
        )
    except services.EmailLimitReached:
        return _attend_form_page(request, form, status=429, error_key="ATTEND_EMAIL_LIMIT")
    badge_url = invitation.badge_url() if created else ""
    return render(
        request,
        "invitations/attend_success.html",
        {
            "created": created,
            "emailed": emailed,
            "badge_url": badge_url,
            # WhatsApp self-share: the phone channel until an SMS provider is decided
            # (DEC-18) — opens WhatsApp with the link ready to send to yourself.
            "whatsapp_url": f"https://wa.me/?text={quote(badge_url)}" if badge_url else "",
        },
    )


def _token_from(raw: str) -> str:
    """Accept a bare token or the full invite URL (what a QR code contains). Anything that
    does not have the shape of a token (a NUL byte, a very long string, odd characters) comes
    back as "" — the callers treat that as "no such token", the same "invalid" answer as an
    unknown one, instead of sending it to PostgreSQL (security review 2026-12-15)."""
    token = raw.strip().rstrip("/").split("/")[-1]
    return token if is_token(token) else ""


@never_cache
@staff_page("invitations.checkin_invitation")
def staff_checkin(request):
    """Door-staff page (docs/routes.md /staff/checkin/). Two steps, so staff can check
    the guest's ID before anything is recorded:

      1. look up — POST action=lookup (typed/scanned token) or pick from the search list
         → shows the guest card (name, organisation, status); nothing is written
      2. confirm — POST action=confirm → services.check_in (atomic, single-use, audited)

    One page for both QR kinds (entry-badges spec 2026-11-24): VIP invitation tokens
    and player badge tokens (registration.services.check_in). Tokens are 128-bit
    random, so a lookup that matches no invitation falls through to the players.

    (The camera scanner, cut-list item 1, will feed step 1; this page works without it.)"""
    from registration import services as registration_services

    result = guest = player = player_game = None
    if request.method == "POST":
        token = _token_from(request.POST.get("token", ""))
        if request.POST.get("action") == "confirm":
            if request.POST.get("kind") == "player":
                result, player = registration_services.check_in(token, request.user)
                player_game = _confirmed_game(player)
            else:
                result, guest = services.check_in(token, request.user)
        else:
            guest = Invitation.objects.filter(token=token).first() if token else None
            if guest is not None:
                if guest.status in (Invitation.Status.CREATED, Invitation.Status.REVOKED):
                    result, guest = services.CheckInResult.INVALID, None
                elif guest.status == Invitation.Status.CHECKED_IN:
                    result = services.CheckInResult.ALREADY
                else:
                    result = "lookup"  # sent → show the card with the confirm button
            else:
                result, player = _player_lookup(token)
                player_game = _confirmed_game(player)

    query = request.GET.get("q", "").strip()
    guests = Invitation.objects.none()
    if "\x00" in query:
        # PostgreSQL cannot compare text containing a NUL byte (it was a 500). Same
        # "invalid" answer as a bad token; nothing is searched.
        query = ""
        if result is None:
            result = services.CheckInResult.INVALID
    if query:
        guests = Invitation.objects.filter(
            Q(guest_name__icontains=query) | Q(organization__icontains=query)
        ).order_by("guest_name")[:20]
    return render(
        request,
        "staff/checkin.html",
        {
            "result": result,
            "guest": guest,
            "player": player,
            "player_game": player_game,
            "query": query,
            "guests": guests,
        },
    )


def _player_lookup(token):
    """Step-1 lookup for a player badge token: shows the card, writes nothing.
    Mirrors registration.services.check_in's gating: only a player holding a
    CONFIRMED seat is valid at the door."""
    from registration.models import Player, Registration

    player = (
        Player.objects.filter(checkin_token=token).select_related("checked_in_by").first()
        if token
        else None
    )
    if (
        player is None
        or not Registration.objects.filter(
            player=player, status=Registration.Status.CONFIRMED
        ).exists()
    ):
        return services.CheckInResult.INVALID, None
    if player.checked_in_at is not None:
        return services.CheckInResult.ALREADY, player
    return "lookup", player


def _confirmed_game(player):
    """Arabic game name for the player card (None when there is no player)."""
    from registration.models import Registration

    if player is None:
        return None
    registration = (
        Registration.objects.filter(player=player, status=Registration.Status.CONFIRMED)
        .select_related("game")
        .first()
    )
    return registration.game.name_ar if registration else None


@never_cache
@staff_page("invitations.view_invitation", superuser_only=True)
def staff_print_vips(request):
    """Printable VIP guest list for the door (docs/operations.md → Event days), the paper
    fallback of /staff/checkin/.

    Name, organisation and a box to tick — the same fields the door page shows, and NO
    contact details: this sheet is handed to door volunteers, who must not see VIP emails
    or phones (audit 2026-11-13, finding 2). Only invitations that can check in are
    listed (SENT, or already CHECKED_IN); unsent and revoked ones are left out.

    Still personal data, so it is treated like an admin export: superuser-only, never
    cached, and every view writes an AuditLog row."""
    guests = list(
        Invitation.objects.filter(
            status__in=[Invitation.Status.SENT, Invitation.Status.CHECKED_IN],
            # VIPs only: self-registered visitors/booth badges would swamp the paper
            # sheet, and the door checks them by QR (attendance-badges spec 2026-12-09).
            kind=Invitation.Kind.VIP,
        ).order_by("guest_name", "pk")
    )
    audit.record(
        request.user,
        "print.vips",
        model=Invitation._meta.label,
        object_id=f"count={len(guests)}",
    )
    return render(request, "staff/print_vips.html", {"guests": guests, "printed_at": printed_at()})
