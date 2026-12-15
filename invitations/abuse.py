"""Application-side limits on /attend/ (reviews 2026-12-09 and 2026-12-13; team audit
2026-12-09).

The Cloudflare rate rule is the first line (docs/operations.md → cache rules); these
limits hold without it, like the beacon's (core/beacon.py, same mechanism and the same
trade-off): counts per fixed window in the process's local-memory cache, no database row
per attempt. Unlike tournament registration (registration/abuse.py), /attend/ has no
seat race to protect, so cheap per-process ceilings are enough; the DB-backed
per-address email budget lives in invitations/services.py (_email_budget_left) and the
database's uniq_active_attendee_phone constraint caps rows per phone regardless of
request volume.

Only POSTs that passed Turnstile count, on every ceiling (review 2026-12-13). Visitors
at the venue share one NAT, so a counter fed by every POST let one person lock everybody
out with cheap junk requests — and counted before Turnstile, a script with no solution
could use up a stranger's phone budget. Unverified traffic is already stopped by
Turnstile and the Cloudflare rule; these ceilings cap what costs a solved challenge
each.

Three ceilings, each a cache counter keyed on an HMAC (never a raw address or phone):

  attend_allowed     POSTs per client network (core.security.network_key — the address
                     for IPv4, the /64 for IPv6) per 10 minutes: the flood ceiling.
  phone_allowed      POSTs naming one phone number per day. Stops one number being
                     replayed all day (each repeat costs a resend check and can mail
                     the stored inbox) — same reasoning as registration's
                     REG_PHONE_ATTEMPTS_PER_DAY (team audit 2026-12-09). It does NOT
                     slow probing across many numbers, which is one POST per number:
                     that is capped only by Turnstile and the two network ceilings
                     (security review 2026-12-15).
  creation_allowed   POSTs per client network per day — caps how many badge rows one
                     network can mint past the 10-minute ceiling (fake rows flood the
                     door check-in list) (team audit 2026-12-09).
"""

import time

from django.conf import settings
from django.core.cache import cache

from core.security import client_ip, hmac_hash, network_hash

WINDOW_SECONDS = 600
DAY_SECONDS = 86400


def _count(prefix: str, hashed: str, period_seconds: int) -> int:
    """Count one event against its fixed window and return the window's total.
    The cache key holds only an HMAC, never the address or phone itself."""
    window = int(time.time() // period_seconds)
    key = f"{prefix}:{hashed}:{window}"
    cache.add(key, 0, timeout=period_seconds + 60)
    try:
        return cache.incr(key)
    except ValueError:  # evicted between add() and incr(): start again at 1
        cache.set(key, 1, timeout=period_seconds + 60)
        return 1


def attend_allowed(request) -> bool:
    """Count this verified POST against its network's 10-minute window; False once over."""
    n = _count("attend", network_hash(client_ip(request)), WINDOW_SECONDS)
    return n <= settings.ATTEND_PER_NETWORK_10MIN


def phone_allowed(normalized_phone: str) -> bool:
    """Count this verified POST against the phone's daily window; False once over."""
    n = _count("attend-phone", hmac_hash(normalized_phone), DAY_SECONDS)
    return n <= settings.ATTEND_PHONE_ATTEMPTS_PER_DAY


def creation_allowed(request) -> bool:
    """Count this verified POST against the network's daily window; False once over."""
    n = _count("attend-created", network_hash(client_ip(request)), DAY_SECONDS)
    return n <= settings.ATTEND_CREATED_PER_NETWORK_DAY
