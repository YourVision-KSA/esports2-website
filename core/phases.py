"""
Site phases, derived from SiteConfig datetimes (docs/product.md §4).

Boundary semantics: an *_opens_at is INCLUSIVE, a *_closes_at is EXCLUSIVE —
at exactly vote_opens_at the phase is VOTE; at exactly vote_closes_at it is PERMITS.

Phases are enforced in views on every request. The scheduler is a convenience,
never the enforcement mechanism (CLAUDE.md hard rule 2).
"""

import enum
from functools import wraps

from django.utils import timezone

from .models import SiteConfig


class Phase(enum.Enum):
    PRE = "pre"
    VOTE = "vote"
    PERMITS = "permits"
    REGISTRATION = "registration"
    EVENT = "event"
    ARCHIVE = "archive"


def current_phase(now=None, config: SiteConfig | None = None) -> Phase:
    """Derive the phase from SiteConfig. Unset datetimes keep earlier phases."""
    now = now or timezone.now()
    cfg = config or SiteConfig.get_solo()

    if cfg.archived:
        return Phase.ARCHIVE

    # Before (or without) a vote window -> PRE
    if not cfg.vote_opens_at or now < cfg.vote_opens_at:
        return Phase.PRE
    if cfg.vote_closes_at and now < cfg.vote_closes_at:
        return Phase.VOTE
    if not cfg.vote_closes_at:
        # Vote opened with no close set: stay in VOTE until configured.
        return Phase.VOTE

    # Vote closed. Before (or without) a registration window -> PERMITS.
    if not cfg.registration_opens_at or now < cfg.registration_opens_at:
        return Phase.PERMITS
    if cfg.registration_closes_at and now < cfg.registration_closes_at:
        return Phase.REGISTRATION
    if not cfg.registration_closes_at:
        return Phase.REGISTRATION

    # Registration closed -> EVENT, until archived.
    return Phase.EVENT


def require_phase(*phases: Phase, closed_key: str = "PHASE_SOON"):
    """Guard a view's writes: outside the allowed phases, POST gets 403 and GET
    renders the closed page (tests: docs/testing.md phase-gate cases).

    The page says "coming soon" (PHASE_SOON) while the window has not opened yet, and
    `closed_key` (e.g. REG_CLOSED) once the window is over. Phase is declared in time order.
    """
    order = list(Phase)
    last_allowed = max(order.index(p) for p in phases)

    def decorator(view):
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            if current_phase() in phases:
                return view(request, *args, **kwargs)
            from .views import phase_closed

            over = order.index(current_phase()) > last_allowed
            key = closed_key if over else "PHASE_SOON"
            # POST: same Arabic closed page as the GET, but 403 so nothing treats it as success.
            return phase_closed(request, key, status=403 if request.method == "POST" else 200)

        return wrapped

    return decorator
