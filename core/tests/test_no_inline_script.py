"""The production Content-Security-Policy (core/middleware.py) has no 'unsafe-inline' in
script-src, so inline event handlers (onclick="...") and inline <script> blocks never run
in production — even though they work in local development. Review 2026-12-07 found the
badge page's print button was dead in production for exactly this reason.

This test scans every template so the mistake cannot come back unnoticed. Behaviour belongs
in a static .js file (static/js/main.js wires up [data-print] buttons, for example)."""

import re
from pathlib import Path

from django.conf import settings

TEMPLATES_DIR = Path(settings.BASE_DIR) / "templates"

# onclick=, onload=, onchange= ... as an HTML attribute.
INLINE_HANDLER = re.compile(r"\son[a-z]+\s*=", re.IGNORECASE)
# A <script> tag without a src attribute = an inline script block. JSON data blocks
# (type="application/json") are not executed, so they are allowed.
SCRIPT_TAG = re.compile(r"<script\b([^>]*)>", re.IGNORECASE)


def _templates():
    return sorted(TEMPLATES_DIR.rglob("*.html"))


def test_templates_exist():
    assert _templates(), "no templates found — wrong TEMPLATES_DIR?"


def test_no_inline_event_handlers_in_templates():
    offenders = []
    for path in _templates():
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if INLINE_HANDLER.search(line):
                offenders.append(f"{path.relative_to(TEMPLATES_DIR)}:{lineno}")
    assert offenders == [], f"inline event handlers are blocked by the CSP: {offenders}"


def test_no_inline_script_blocks_in_templates():
    offenders = []
    for path in _templates():
        text = path.read_text(encoding="utf-8")
        for match in SCRIPT_TAG.finditer(text):
            attrs = match.group(1).lower()
            if "src=" in attrs or "application/json" in attrs:
                continue
            offenders.append(str(path.relative_to(TEMPLATES_DIR)))
    assert offenders == [], f"inline <script> blocks are blocked by the CSP: {offenders}"


def test_print_buttons_are_wired_in_main_js():
    main_js = (Path(settings.BASE_DIR) / "static" / "js" / "main.js").read_text(encoding="utf-8")
    assert "[data-print]" in main_js
    badge = (TEMPLATES_DIR / "badges" / "badge.html").read_text(encoding="utf-8")
    assert "data-print" in badge
