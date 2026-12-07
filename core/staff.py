"""Gate for the custom staff pages (/staff/results/, /staff/checkin/, /staff/print/...).

Audit 2026-11-13, finding 8: these pages checked only a model permission, so their
2FA protection depended on the admin login being the only way in. This gate checks it
itself: the user must be staff, hold the permission, and — when REQUIRE_2FA is on (always
in production) — have verified a TOTP device in this session (django_otp's OTPMiddleware
sets user.is_verified()). Anonymous visitors are redirected to the staff login (?next=);
a signed-in user who fails any check above gets 403, like permission_required(raise_exception).

superuser_only=True is for pages that show personal data (the printed player and VIP
lists): like the admin CSV exports, only admins may open them, whatever permissions a
staff group is given by mistake.
"""

from functools import wraps

from django.conf import settings
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied


def staff_page(perm: str, *, superuser_only: bool = False):
    def decorator(view):
        @wraps(view)
        def wrapped(request, *args, **kwargs):
            user = request.user
            # Not signed in (or the session expired): send to the staff login and come
            # back here afterwards, instead of a dead-end 403. LOGIN_URL = /staff/login/.
            if not user.is_authenticated:
                return redirect_to_login(request.get_full_path(), settings.LOGIN_URL)
            if not (user.is_active and user.is_staff):
                raise PermissionDenied
            if superuser_only and not user.is_superuser:
                raise PermissionDenied
            if not user.has_perm(perm):
                raise PermissionDenied
            if settings.REQUIRE_2FA and not getattr(user, "is_verified", lambda: False)():
                raise PermissionDenied
            return view(request, *args, **kwargs)

        return wrapped

    return decorator


def printed_at() -> str:
    """'تاريخ الطباعة: 2026-11-25 21:40' in Riyadh time, for the printed sheets
    (/staff/print/...). Paper is the master record on event days, so every copy says how
    current it is."""
    from django.utils import timezone

    from .content import CONTENT

    now = timezone.localtime(timezone.now())  # TIME_ZONE = "Asia/Riyadh"
    return CONTENT["PRINT_AS_OF"].replace("{time}", now.strftime("%Y-%m-%d %H:%M"))
