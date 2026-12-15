"""URL map — mirrors docs/routes.md exactly. Admin lives at /staff/ (not /admin/)."""

from django.conf import settings
from django.contrib import admin
from django.urls import include, path

from bracket import views as bracket_views
from core import views as core_views
from invitations import views as invitation_views
from registration import views as registration_views

# In production the Django admin requires a verified TOTP device
# (CLAUDE.md hard rule 4). Locally this can be relaxed via REQUIRE_2FA=False.
if settings.REQUIRE_2FA:
    from django_otp.admin import OTPAdminSite

    admin.site.__class__ = OTPAdminSite

# One-step login (password + TOTP code checked together, one generic error) with an
# application-side failure throttle — core/staff_login.py (security assessment
# 2026-11-19, YV-38).
from core.staff_login import StaffLoginForm  # noqa: E402

admin.site.login_form = StaffLoginForm
# django-otp's login template shows the code field only after a correct password, which
# this one-step form never reaches: with it, the page had no code field and nobody could
# sign in while 2FA was on (QA 2026-12-15).
admin.site.login_template = "core/staff_login.html"

urlpatterns = [
    path("", core_views.home, name="home"),
    path("healthz", core_views.healthz, name="healthz"),
    path("credits/", core_views.credits, name="credits"),
    path("privacy/", core_views.privacy, name="privacy"),
    path("beacon/3d", core_views.beacon_tier, name="beacon-tier"),
    path("vote/", include("voting.urls")),
    path("register/", include("registration.urls")),
    path("r/", include("registration.manage_urls")),
    path("bracket/", include("bracket.urls")),
    path("api/", include("bracket.api_urls")),
    path("attend/", invitation_views.attend, name="attend"),
    path("invite/", include("invitations.urls")),
    path("staff/results/", include("bracket.staff_urls")),
    path("staff/checkin/", include("invitations.staff_urls")),
    # Printed event-day fallback (docs/operations.md → Event days). Before "staff/",
    # which would otherwise send these paths to the Django admin.
    path("staff/print/bracket/", bracket_views.staff_print_bracket, name="staff-print-bracket"),
    path(
        "staff/print/players/",
        registration_views.staff_print_players,
        name="staff-print-players",
    ),
    path("staff/print/vips/", invitation_views.staff_print_vips, name="staff-print-vips"),
    path("staff/", admin.site.urls),
    path("internal/", include("core.internal_urls")),
]

handler404 = "core.views.error_404"
handler500 = "core.views.error_500"
handler403 = "core.views.error_403"
