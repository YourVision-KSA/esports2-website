"""Vote views (docs/routes.md). All BYPASS routes: no-store, CSRF as normal.

Voter token: 128-bit random value in a signed, HttpOnly, Secure cookie
(docs/voting.md flow step 1).
"""

import secrets

from django.conf import settings
from django.core import signing
from django.shortcuts import render
from django.views.decorators.cache import never_cache

from core import privacy, turnstile
from core.models import Game
from core.phases import Phase, current_phase
from core.security import came_through_cloudflare, client_ip
from core.views import phase_closed

from . import services
from .forms import VoterForm

COOKIE_SALT = "voter-token"
COOKIE_MAX_AGE = 60 * 60 * 24 * 14  # vote window + margin


def _get_voter_token(request) -> str | None:
    raw = request.COOKIES.get(settings.VOTER_COOKIE_NAME)
    if not raw:
        return None
    try:
        return signing.loads(raw, salt=COOKIE_SALT, max_age=COOKIE_MAX_AGE)
    except signing.BadSignature:
        return None


def _set_voter_cookie(response, token: str):
    response.set_cookie(
        settings.VOTER_COOKIE_NAME,
        signing.dumps(token, salt=COOKIE_SALT),
        max_age=COOKIE_MAX_AGE,
        httponly=True,
        secure=not settings.DEBUG,
        samesite="Lax",
    )


# Valid autonomous system numbers are 32-bit (RFC 6793); 0 is reserved.
_MAX_ASN = 2**32 - 1


def _asn(request) -> int | None:
    """The client's ASN, from the X-Client-ASN header a Cloudflare Transform Rule sets
    from ip.src.asnum (docs/operations.md → Cloudflare checklist).

    Trusted ONLY when the request came through Cloudflare (valid origin-shield token):
    any other X-Client-ASN was written by the client, which could dodge the datacenter
    hold or forge the review data (security assessment 2026-11-19, YV-39). Values that
    are not a plain decimal number in the 32-bit ASN range are ignored."""
    if not came_through_cloudflare(request):
        return None
    raw = request.headers.get("X-Client-ASN", "").strip()
    if not (raw.isascii() and raw.isdecimal()):
        return None
    asn = int(raw)
    return asn if 0 < asn <= _MAX_ASN else None


def _form_page(request, games, *, form=None, error_key=None, checked=(), status=200):
    """Render the ballot form. `checked` = game ids to keep ticked (a rejected submit must
    not wipe the visitor's choices); `form` = a bound VoterForm so typed name/phone/email
    survive a rejected submit too; error_key is "ERR_RETRY" or "VOTE_COUNT" (wrong number
    of ticks: the form then states how many to pick)."""
    return render(
        request,
        "voting/form.html",
        {
            "games": games,
            "form": form if form is not None else VoterForm(),
            "error_key": error_key,
            "checked": set(checked),
            # The widget is shown only when the server will actually check it (same gate
            # as the registration form).
            "turnstile_site_key": settings.TURNSTILE_SITE_KEY if settings.TURNSTILE_ENABLED else "",
        },
        status=status,
    )


@never_cache
def vote(request):
    phase = current_phase()
    if phase != Phase.VOTE:
        # Writes outside the window are refused regardless of how the request
        # got here (docs/testing.md test_vote_phase_gate).
        if request.method == "POST":
            # Same themed Arabic page as the GET, with 403 (docs/routes.md).
            key = "PHASE_SOON" if phase == Phase.PRE else "VOTE_CLOSED"
            return phase_closed(request, key, status=403)
        if phase == Phase.PRE:
            return render(request, "core/closed.html", {"message_key": "PHASE_SOON"})
        # After close: show results (docs/voting.md: publish counted + held totals).
        return results(request)

    # The vote sets a cookie and stores hashed network/browser + ballots, so it waits for a
    # complete privacy notice like /register/ and /attend/ (privacy review 2026-12-15).
    if not privacy.notice_complete():
        return phase_closed(request, "PHASE_SOON", status=403 if request.method == "POST" else 200)

    games = Game.objects.filter(status=Game.Status.CANDIDATE)
    token = _get_voter_token(request)

    if request.method == "POST":
        # isdecimal(), not isdigit(): "²".isdigit() is True but int("²") raises → was a 500
        # (audit 2026-11-13). Arabic-Indic digits are decimal and int() accepts them.
        # len <= 9: int() refuses a string of more than 4300 digits (a 500 before Turnstile);
        # real game ids are far below 10**9, and anything longer is not a game anyway.
        choice_ids = [
            int(v) for v in request.POST.getlist("choices") if v.isdecimal() and len(v) <= 9
        ]
        form = VoterForm(request.POST)

        # docs/voting.md flow step 2b: the ballot's shape is checked BEFORE the Turnstile
        # token is spent, so a wrong number of ticks lets the visitor fix it and resend
        # with the same solved challenge instead of burning it. The bound form keeps what
        # the visitor typed.
        try:
            services.validate_choices(choice_ids)
        except services.InvalidChoices:
            response = _form_page(
                request, games, form=form, error_key="VOTE_COUNT", checked=choice_ids, status=400
            )
            if not token:
                _set_voter_cookie(response, secrets.token_urlsafe(16))
            return response

        if not token:
            # Cookie missing/invalid: re-issue and ask to resubmit (one retry). The ticks
            # and the typed voter details are kept so the visitor only has to press send
            # again (the bound form re-renders what they typed).
            token = secrets.token_urlsafe(16)
            response = _form_page(
                request, games, form=form, error_key="ERR_RETRY", checked=choice_ids, status=400
            )
            _set_voter_cookie(response, token)
            return response

        if not form.is_valid():
            # Field errors render under their own fields (same pattern as registration).
            return _form_page(request, games, form=form, checked=choice_ids, status=400)

        ts_ok = turnstile.verify(request.POST.get("cf-turnstile-response", ""), client_ip(request))
        try:
            services.cast_ballot(
                voter_token=token,
                choice_ids=choice_ids,
                turnstile_ok=ts_ok,
                ip=client_ip(request),
                ua=request.headers.get("User-Agent", ""),
                asn=_asn(request),
                voter_name=form.cleaned_data["full_name"],
                voter_phone=form.cleaned_data["phone"],
                voter_email=form.cleaned_data["email"],
                has_team=form.cleaned_data["has_team"],
                team_size=form.cleaned_data["team_size"],
            )
        except services.AlreadyVoted:
            # Same page for a duplicate browser token, email or phone: one vote per person.
            return render(request, "voting/done.html", {"message_key": "VOTE_DUP"})
        except services.InvalidChoices:
            # Wrong number of games (or one that is not a candidate): say how many to pick
            # and keep what the visitor ticked and typed.
            return _form_page(
                request, games, form=form, error_key="VOTE_COUNT", checked=choice_ids, status=400
            )
        # Held ballots, and ballots dropped by the unsolved ceiling (cast_ballot returns
        # None), see the same success page (docs/voting.md).
        return render(request, "voting/done.html", {"message_key": "VOTE_DONE"})

    # GET: issue the token cookie if the browser has none.
    response = _form_page(request, games)
    if not token:
        _set_voter_cookie(response, secrets.token_urlsafe(16))
    return response


@never_cache
def results(request):
    """Totals page — only after the vote closes. The live tally stays hidden."""
    phase = current_phase()
    if phase in (Phase.PRE, Phase.VOTE):
        return render(request, "core/closed.html", {"message_key": "PHASE_SOON"})
    return render(request, "voting/results.html", {"tally": services.tally()})
