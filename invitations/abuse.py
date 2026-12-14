"""Application-side flood limit on /attend/ (review 2026-12-09).

The Cloudflare rate rule is the first line (docs/operations.md → cache rules); this
limit holds without it, like the beacon's (core/beacon.py, same mechanism and the same
trade-off): ATTEND_PER_NETWORK_10MIN POSTs per client network (core.security.network_key
— the address for IPv4, the /64 for IPv6) per fixed 10-minute window, counted in the
process's local-memory cache. No database row is written per attempt — unlike tournament
registration (registration/abuse.py), /attend/ has no seat race to protect, so a cheap
per-process ceiling against floods is enough; the per-address email throttle lives in
invitations/services.py (RESEND_WINDOW) and the database's uniq_active_attendee_phone
constraint caps rows per phone regardless of request volume.

Only POSTs that passed Turnstile count (review 2026-12-13). Visitors at the venue share
one NAT, so a counter fed by every POST let one person lock everybody out for ten
minutes with cheap junk requests. Unverified traffic is already stopped by Turnstile and
the Cloudflare rule; this ceiling caps what costs a solved challenge each.
"""

import time

from django.conf import settings
from django.core.cache import cache

from core.security import client_ip, network_hash

WINDOW_SECONDS = 600


def attend_allowed(request) -> bool:
    """Count this POST against its network's window; False once over the limit.
    The cache key holds only the HMAC of the network, never the address."""
    window = int(time.time() // WINDOW_SECONDS)
    key = f"attend:{network_hash(client_ip(request))}:{window}"
    cache.add(key, 0, timeout=WINDOW_SECONDS + 60)
    try:
        n = cache.incr(key)
    except ValueError:  # evicted between add() and incr(): start again at 1
        cache.set(key, 1, timeout=WINDOW_SECONDS + 60)
        n = 1
    return n <= settings.ATTEND_PER_NETWORK_10MIN
