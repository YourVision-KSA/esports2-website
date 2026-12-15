"""
Production settings (Cloud Run + Cloud SQL, me-central2 — docs/operations.md).

Every value here that differs from base is a hardening step; do not relax them.
Misconfiguration fails CLOSED: the app refuses to start (tested in a subprocess by
core/tests/test_production_settings.py).
"""

import ipaddress
from urllib.parse import urlsplit

from .base import *  # noqa: F401,F403
from .base import MIDDLEWARE, env

DEBUG = False
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS")  # required, no default

# Behind Cloudflare + Cloud Run: both terminate TLS.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
# No site JavaScript reads the CSRF cookie (forms carry the token), so hide it from scripts.
CSRF_COOKIE_HTTPONLY = True
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[])
# 30 days until the final domain is fixed (DEC-04); raise to 1 year (31536000) then.
SECURE_HSTS_SECONDS = env.int("SECURE_HSTS_SECONDS", default=60 * 60 * 24 * 30)
SECURE_HSTS_INCLUDE_SUBDOMAINS = True

# Content-Security-Policy from the app as well as from the Cloudflare Transform Rule
# (docs/operations.md → Cloudflare checklist step 6), so a missing edge rule or a request
# that reaches the origin some other way is still covered (audit 2026-11-13).
# First in the list on purpose: responses that an earlier middleware returns by itself
# (https redirect, origin-shield 403, CSRF failure) must carry the header too.
MIDDLEWARE = ["core.middleware.SecurityHeadersMiddleware", *MIDDLEWARE]

# Sessions exist only for staff (public pages set no cookies — CLAUDE.md rule 8).
# 12 h instead of Django's 2-week default limits a stolen admin session's lifetime.
SESSION_COOKIE_AGE = 60 * 60 * 12

EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"

# Logging (security review 2026-12-15). Without a LOGGING setting and with ADMINS empty,
# Django's only handler for a server error with DEBUG=False is "mail the admins", which
# goes nowhere: a 500 left no traceback, so the Cloud Error Reporting and severity>=ERROR
# alert in docs/operations.md → Monitoring never saw it. Everything goes to stderr, which
# Cloud Run ships to Cloud Logging; the traceback in the record is what Error Reporting groups.
#   * ADMINS stays EMPTY on purpose: the admin-mail report would carry the request's
#     POST data (names, phones, emails) by email.
#   * The console handler prints the message and the traceback only, never request.POST,
#     headers or cookies. django.request is held at ERROR so 404/400 lines (whose path can
#     contain a token) are not written at all; the platform request log has status codes.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "plain": {"format": "%(levelname)s %(name)s %(message)s"},
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "stream": "ext://sys.stderr",
            "formatter": "plain",
        },
    },
    "root": {"handlers": ["console"], "level": "WARNING"},
    "loggers": {
        "django.request": {"handlers": ["console"], "level": "ERROR", "propagate": False},
    },
}

# 2FA is mandatory for staff in production (CLAUDE.md hard rule 4).
REQUIRE_2FA = True


# ---------------------------------------------------------------------------------------
# Fail fast if production is misconfigured.
# ---------------------------------------------------------------------------------------
def _fail(message: str):
    raise RuntimeError(f"Production misconfiguration: {message}")


for _name in (
    "SECRET_KEY",
    "SIGNALS_SALT",
    "TURNSTILE_SECRET",
    "TURNSTILE_SITE_KEY",
    "INTERNAL_TOKEN",
    "SITE_BASE_URL",
):
    if not env(_name, default=""):
        _fail(f"{_name} is not set")
if env("SECRET_KEY") == "dev-only-change-me":
    _fail("SECRET_KEY is the dev default")
if env("SIGNALS_SALT") == "dev-only-salt":
    _fail("SIGNALS_SALT is the dev default")

# Secrets must be strong, not merely present (security review 2026-12-15): a value copied
# from the public Dockerfile ("build-only"), a "dev-only-..." default, or one or two
# characters would start the site with a guessable signing key or shield token. 32
# characters after stripping is what `python -c "import secrets; print(secrets.token_urlsafe(32))"`
# (43 characters) comfortably clears. Cloudflare's own keys have no fixed length, so the
# Turnstile pair is only checked for the placeholders.
_MIN_SECRET_LENGTH = 32


def _placeholder(value: str) -> bool:
    value = value.strip()
    return value == "build-only" or value.startswith("dev-only-")


def _require_strong(name: str, value: str) -> None:
    if _placeholder(value):
        _fail(f"{name} is a placeholder or dev default")
    if len(value.strip()) < _MIN_SECRET_LENGTH:
        _fail(f"{name} must be at least {_MIN_SECRET_LENGTH} characters")


_require_strong("SECRET_KEY", env("SECRET_KEY"))
_require_strong("SIGNALS_SALT", env("SIGNALS_SALT"))
_require_strong("INTERNAL_TOKEN", env("INTERNAL_TOKEN"))
for _name in ("TURNSTILE_SECRET", "TURNSTILE_SITE_KEY"):
    if _placeholder(env(_name)):
        _fail(f"{_name} is a placeholder or dev default")

# Turnstile: the bot check on the vote AND on registration. "False" in production would
# silently wave every request through (core/turnstile.py), so it is not an option here.
if not env.bool("TURNSTILE_ENABLED", default=True):
    _fail("TURNSTILE_ENABLED must not be False")
TURNSTILE_ENABLED = True
# Cloudflare's documented test keys always pass (or always fail) — never in production.
if env("TURNSTILE_SITE_KEY").startswith(("1x0000", "2x0000", "3x0000")):
    _fail("TURNSTILE_SITE_KEY is a Cloudflare test key")
if env("TURNSTILE_SECRET").startswith(("1x0000", "2x0000", "3x0000")):
    _fail("TURNSTILE_SECRET is a Cloudflare test key")

# Absolute links in emails and VIP QR codes. Must be the public https origin, no path.
SITE_BASE_URL = env("SITE_BASE_URL").strip().rstrip("/")


def _public_https_origin(url: str) -> bool:
    """https, a real public host (a dotted name, not localhost or a private/loopback IP),
    and nothing after it: no path, query, fragment or credentials."""
    try:
        parts = urlsplit(url)
        host = parts.hostname
        _ = parts.port  # raises ValueError for a malformed port
    except ValueError:
        return False
    if parts.scheme != "https" or not host:
        return False
    if parts.path or parts.query or parts.fragment or parts.username or parts.password:
        return False
    if "?" in url or "#" in url:  # an EMPTY query/fragment still makes a bad prefix
        return False
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return "." in host and host != "localhost" and not host.endswith(".localhost")
    return address.is_global


if not _public_https_origin(SITE_BASE_URL):
    _fail(
        "SITE_BASE_URL must be the public https:// origin: a real host, no path or query "
        "(e.g. https://example.sa)"
    )

# Origin shield (core/middleware.py). Without it the *.run.app URL skips Cloudflare's rate
# rules and client_ip() falls back to the socket address. A deployment that is knowingly
# not behind Cloudflare (e.g. a staging service) must say so explicitly.
CF_ORIGIN_TOKEN = env("CF_ORIGIN_TOKEN", default="")
if not CF_ORIGIN_TOKEN and not env.bool("ALLOW_NO_ORIGIN_SHIELD", default=False):
    _fail("CF_ORIGIN_TOKEN is not set (set ALLOW_NO_ORIGIN_SHIELD=True only for staging)")
if CF_ORIGIN_TOKEN:  # a set shield token is a secret: " " or "x" would be a guessable one
    _require_strong("CF_ORIGIN_TOKEN", CF_ORIGIN_TOKEN)
