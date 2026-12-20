"""
Base settings shared by all environments.

Environment-specific files (local.py, production.py) import * from here and
override. Secrets come ONLY from environment variables (CLAUDE.md rule).
"""

from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
# Read .env from the project root if present (local development convenience).
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("SECRET_KEY", default="dev-only-change-me")
DEBUG = env.bool("DEBUG", default=False)
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=[])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Staff two-factor auth (CLAUDE.md hard rule 4)
    "django_otp",
    "django_otp.plugins.otp_totp",
    # Project apps (docs/architecture.md boundaries)
    "core",
    "voting",
    "registration",
    "bracket",
    "invitations",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # Rejects requests that bypassed Cloudflare (active only when CF_ORIGIN_TOKEN is set)
    "core.middleware.CloudflareOriginMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django_otp.middleware.OTPMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "esports.urls"

# Themed Arabic page instead of Django's English "CSRF verification failed" (rehearsal 2026-12-07).
CSRF_FAILURE_VIEW = "core.views.csrf_failure"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                # All Arabic user-facing text + current phase (CLAUDE.md rule 1)
                "core.context.site_context",
            ],
        },
    },
]

WSGI_APPLICATION = "esports.wsgi.application"

# One managed PostgreSQL database; the only source of truth (docs/architecture.md).
DATABASES = {
    "default": env.db(
        "DATABASE_URL", default="postgres://postgres:postgres@127.0.0.1:5432/esports"
    ),
}
DATABASES["default"]["CONN_MAX_AGE"] = env.int("CONN_MAX_AGE", default=60)
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 12},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Times: store UTC, display Riyadh (CLAUDE.md hard rule 6).
LANGUAGE_CODE = "ar"
TIME_ZONE = "Asia/Riyadh"
USE_I18N = False  # strings come from core/content.py, not gettext
USE_TZ = True

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"


def _immutable_static(path: str, url: str) -> bool:
    """Files WhiteNoise may cache for a year (docs/routes.md → Static assets).
    Django's hashed copies (name.<12 hex>.ext) plus Vite's output in /static/dist/assets/,
    whose names are already content-hashed (name-<hash>.js) and are imported by those
    exact names from other chunks, so they must stay unrenamed."""
    import re

    return url.startswith(STATIC_URL + "dist/assets/") or bool(re.search(r"\.[0-9a-f]{12}\.", url))


WHITENOISE_IMMUTABLE_FILE_TEST = _immutable_static
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    # Hashed filenames so /static/* can be cached for 1 year (docs/routes.md)
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

# Email: senders go through the OutboxEmail table, never inline (docs/data-model.md).
EMAIL_HOST = env("EMAIL_HOST", default="")
EMAIL_PORT = env.int("EMAIL_PORT", default=587)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = True
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="noreply@localhost")

LOGIN_URL = "/staff/login/"
# Where a login without a ?next= lands: the staff home (the Django admin index). Django's
# default is /accounts/profile/, which does not exist here and would be a 404 (review 2026-12-15).
LOGIN_REDIRECT_URL = "/staff/"

# ---------------------------------------------------------------------------
# Project settings (documented in docs/voting.md and docs/data-model.md)
# ---------------------------------------------------------------------------

# HMAC salt for hashing IPs/UAs. Raw values are NEVER stored (CLAUDE.md rule 7).
SIGNALS_SALT = env("SIGNALS_SALT", default="dev-only-salt")

# Voting (docs/voting.md). One game per ballot (DEC-03, 2026-12-16: identified voter,
# Hussein's vote definition). A constant, not an environment setting: the vote page
# renders radio buttons, so any other value would make every ballot fail the count check
# and nobody could vote. voting/checks.py (voting.E001) refuses to start if it is
# changed here; changing it means building checkboxes first.
CHOICES_PER_BALLOT = 1
VOTE_IP_HOURLY_LIMIT = env.int("VOTE_IP_HOURLY_LIMIT", default=5)
VOTE_UA_IP_10MIN_LIMIT = env.int("VOTE_UA_IP_10MIN_LIMIT", default=3)
# Ballots that did NOT pass Turnstile are HELD and left out of the two burst counts above,
# so they need a ceiling of their own: per client network per hour, above it the visitor
# sees the usual success page but nothing is stored (voting/services.py). Counted in the
# database like the limits above. Sized for a campus NAT during a short Turnstile outage
# (when every ballot is unsolved) while still stopping a loop that never solves a challenge.
VOTE_UNSOLVED_PER_NETWORK_HOUR = env.int("VOTE_UNSOLVED_PER_NETWORK_HOUR", default=30)
VOTER_COOKIE_NAME = "vt"

# Registration abuse limits (audit 2026-11-13, finding 1; registration/abuse.py).
# Application-side, per client — behind Cloudflare the client is CF-Connecting-IP
# (core/security.client_ip).
#
# Sized for the real audience: most players register from the university network, where
# the whole campus leaves through one address (NAT) — so "per client IP" means "per
# campus". And a "device" is only IP + user agent, which is IDENTICAL for every phone of
# the same model and OS version on that network; it cannot tell two students apart.
# The defaults therefore let half of all places (48 seats + 24 waitlist = 72) come from
# one network in a day, and a dozen from one phone model, while still stopping a script
# from taking everything. Turnstile and the Cloudflare rate rule do the fine-grained work.
# Runbook and the staging note: docs/operations.md → "Registration abuse".
#
# REG_IP_ATTEMPTS_PER_10MIN counts only VERIFIED attempts (valid form + passed Turnstile);
# REG_IP_FLOOD_PER_10MIN counts every attempt and is only a ceiling against raw floods
# (security assessment 2026-11-19, YV-06). "Network" = the address for IPv4, the /64 for
# IPv6 (core.security.network_key, YV-07).
REG_IP_ATTEMPTS_PER_10MIN = env.int("REG_IP_ATTEMPTS_PER_10MIN", default=60)
REG_IP_FLOOD_PER_10MIN = env.int("REG_IP_FLOOD_PER_10MIN", default=600)
REG_IP_REGISTRATIONS_PER_DAY = env.int("REG_IP_REGISTRATIONS_PER_DAY", default=36)
REG_DEVICE_REGISTRATIONS_PER_DAY = env.int("REG_DEVICE_REGISTRATIONS_PER_DAY", default=12)
REG_PHONE_ATTEMPTS_PER_DAY = env.int("REG_PHONE_ATTEMPTS_PER_DAY", default=5)

# Hero 3D tier beacon (/beacon/3d, core/beacon.py): beacons per client network per
# 10 minutes, kept in process memory. One beacon per tab session, so a whole campus NAT
# rarely needs more; above it counts are dropped (204 → 429), never an error page.
BEACON_PER_NETWORK_10MIN = env.int("BEACON_PER_NETWORK_10MIN", default=60)

# Attendance registration (/attend/, invitations/abuse.py): Turnstile-verified POSTs per
# client network per 10 minutes, kept in process memory like the beacon's. Generous —
# visitors registering from the venue Wi-Fi share one NAT; above it the POST gets 429
# with the Arabic rate-limit message (reviews 2026-12-09 and 2026-12-13).
ATTEND_PER_NETWORK_10MIN = env.int("ATTEND_PER_NETWORK_10MIN", default=120)
# Per-address limits on /attend/ (invitations/services.py, review 2026-12-13): active
# self-registered badges one email address may hold (a booth may register its staff
# under one company address), and badge emails one address receives per 15 minutes.
ATTEND_PER_EMAIL = env.int("ATTEND_PER_EMAIL", default=10)
ATTEND_EMAILS_PER_ADDRESS = env.int("ATTEND_EMAILS_PER_ADDRESS", default=3)

# Daily /attend/ ceilings (team audit 2026-12-09), counted only after Turnstile passed
# (invitations/abuse.py, same reasoning as the 10-minute ceiling above).
#   * POSTs naming one phone per day: stops one number being replayed all day, the same
#     purpose as registration's REG_PHONE_ATTEMPTS_PER_DAY.
#   * Verified POSTs per network per day: caps how many badge rows one network can mint
#     past the 10-minute window. The venue Wi-Fi is one NAT, so on event day every
#     visitor who registers on site counts against one network: the default leaves room
#     for a few thousand of them (review 2026-12-15; 500 would have turned visitors away
#     at the door). Set it from the expected attendance before the day.
# Unlike registration's limits (exact, in the database), both are cache counters held
# per process over fixed UTC days: best-effort ceilings, multiplied by the number of
# workers and instances and restarted with the process.
ATTEND_PHONE_ATTEMPTS_PER_DAY = env.int("ATTEND_PHONE_ATTEMPTS_PER_DAY", default=10)
ATTEND_CREATED_PER_NETWORK_DAY = env.int("ATTEND_CREATED_PER_NETWORK_DAY", default=3000)

# Badge emails one address receives per day, on top of the 15-minute window above:
# without it, replaying one phone number every window still lands 96 door-credential
# emails a day on the stored inbox (team audit 2026-12-09). Over the cap the badge is
# still created and its link still shown on screen — only the email is skipped.
ATTEND_EMAILS_PER_ADDRESS_DAY = env.int("ATTEND_EMAILS_PER_ADDRESS_DAY", default=6)

# Cloudflare Turnstile. When disabled (local dev), the server treats the
# challenge as passed. In production it MUST be enabled (production.py refuses to start
# otherwise). Used by the vote AND the registration form.
TURNSTILE_ENABLED = env.bool("TURNSTILE_ENABLED", default=True)
TURNSTILE_SITE_KEY = env("TURNSTILE_SITE_KEY", default="")
TURNSTILE_SECRET = env("TURNSTILE_SECRET", default="")

# Shared secret for scheduler-called endpoints (/internal/...).
INTERNAL_TOKEN = env("INTERNAL_TOKEN", default="")

# Secret header a Cloudflare Transform Rule adds to every proxied request
# (docs/operations.md → Cloudflare checklist). When set, requests that did not come
# through Cloudflare are rejected (core/middleware.py) and CF-Connecting-IP becomes
# trustworthy (core/security.py). Empty = disabled (local dev; pre-Cloudflare).
CF_ORIGIN_TOKEN = env("CF_ORIGIN_TOKEN", default="")

# Outbox retry policy (docs/data-model.md).
OUTBOX_MAX_ATTEMPTS = 5

# Require TOTP for /staff/ (True in production).
REQUIRE_2FA = env.bool("REQUIRE_2FA", default=False)

# /staff/login/ failure throttle (core/staff_login.py, YV-38): failures per typed
# username and per client network (IPv4 address / IPv6 /64) within the window.
STAFF_LOGIN_WINDOW_MINUTES = env.int("STAFF_LOGIN_WINDOW_MINUTES", default=15)
STAFF_LOGIN_FAILURES_PER_ACCOUNT = env.int("STAFF_LOGIN_FAILURES_PER_ACCOUNT", default=5)
STAFF_LOGIN_FAILURES_PER_NETWORK = env.int("STAFF_LOGIN_FAILURES_PER_NETWORK", default=20)

# Base URL used when building absolute links in emails (manage links, invites).
SITE_BASE_URL = env("SITE_BASE_URL", default="http://127.0.0.1:8000")
