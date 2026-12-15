"""Origin shield: in production every request must come through Cloudflare.

Security review 2026-10-22 (finding M1): the Cloud Run URL is publicly reachable, so
without this check an attacker could talk to the origin directly — bypassing
Cloudflare's rate limits and Turnstile edge rules, and spoofing the CF-Connecting-IP
header that the vote's per-IP burst detection hashes.

A Cloudflare Transform Rule adds a secret ``X-Origin-Token`` header to every proxied
request (docs/operations.md → Cloudflare checklist). When ``CF_ORIGIN_TOKEN`` is set,
requests without that exact header are rejected. Empty setting = disabled (local
development, and production until Cloudflare is configured).

Exempt paths, which are called directly at the origin on purpose:
  /healthz    — uptime checks and the deploy smoke test
  /internal/  — Cloud Scheduler ticks; authenticated by their own INTERNAL_TOKEN
"""

from django.conf import settings
from django.http import HttpResponseForbidden

from .security import came_through_cloudflare

EXEMPT_PREFIXES = ("/healthz", "/internal/")


class CloudflareOriginMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if settings.CF_ORIGIN_TOKEN and not request.path.startswith(EXEMPT_PREFIXES):
            # Byte comparison: a non-ASCII header is a 403, not a 500 (YV-40).
            if not came_through_cloudflare(request):
                return HttpResponseForbidden()
        return self.get_response(request)


# Same policy as the Cloudflare Transform Rule (docs/operations.md → Cloudflare checklist
# step 6) — change BOTH together. Turnstile (vote + registration) needs the two
# challenges.cloudflare.com entries. The 3D hero (frontend/src/scene.js) needs three more:
#   'wasm-unsafe-eval'   the meshopt decoder that unpacks the model is WebAssembly
#                        (this allows compiling WebAssembly only — not eval() of text)
#   blob: in connect-src / img-src   the model's textures are embedded in the .glb;
#                        the loader hands each one to the browser as a blob: URL
# Without them the scene fails to load and every visitor gets the static poster.
CONTENT_SECURITY_POLICY = (
    "default-src 'self'; "
    "script-src 'self' 'wasm-unsafe-eval' https://challenges.cloudflare.com; "
    "frame-src https://challenges.cloudflare.com; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; "
    "connect-src 'self' blob:; "
    "worker-src 'self' blob:; "
    "base-uri 'none'; "
    "form-action 'self'; "
    "frame-ancestors 'none'"
)


# Browser features switched off for the whole site (security review 2026-12-15). The only
# one in use is the camera, for the door QR scanner (frontend/src/scanner.js, /staff/checkin/),
# and only on our own origin — never in an embedded frame. Features not listed keep the
# browser default; clipboard-write (the "copy link" button) is deliberately not listed.
PERMISSIONS_POLICY = ", ".join(
    [
        "camera=(self)",
        "microphone=()",
        "geolocation=()",
        "payment=()",
        "usb=()",
        "bluetooth=()",
        "serial=()",
        "hid=()",
        "accelerometer=()",
        "gyroscope=()",
        "magnetometer=()",
        "midi=()",
        "display-capture=()",
        "interest-cohort=()",
    ]
)


class SecurityHeadersMiddleware:
    """Adds Content-Security-Policy and Permissions-Policy unless the response already has
    them (production only, see esports/settings/production.py). Audit 2026-11-13: until now
    the CSP existed only as an edge rule, so any path around Cloudflare had none.

    Must be the FIRST entry in MIDDLEWARE: a middleware only sees responses produced
    after it in the list, and the origin-shield 403, the https redirect and the CSRF
    failure page are produced by earlier ones."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response.headers.setdefault("Content-Security-Policy", CONTENT_SECURITY_POLICY)
        response.headers.setdefault("Permissions-Policy", PERMISSIONS_POLICY)
        return response
