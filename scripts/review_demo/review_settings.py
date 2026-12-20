"""Local review settings (scripts/review_demo/start.sh). NEVER for a public server:
DEBUG on, 2FA off, and the privacy-notice gate is treated as complete so every form opens."""

# ruff: noqa: I001  (the settings import must come first)
import os
from esports.settings.local import *  # noqa
import core.privacy as _p

_p.unfilled_placeholders = lambda: []
DEBUG = True
ALLOWED_HOSTS = ["127.0.0.1", "localhost"]
SITE_BASE_URL = os.environ.get("REVIEW_BASE", "http://127.0.0.1:8131")
REQUIRE_2FA = False
