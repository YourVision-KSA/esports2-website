"""Small presentation helpers for the Arena Night templates."""

import json
import re
from functools import lru_cache

from django import template
from django.conf import settings
from django.contrib.staticfiles.finders import find
from django.templatetags.static import static
from django.utils.html import conditional_escape
from django.utils.safestring import mark_safe

register = template.Library()

# Per-game accent for the card rule (docs/frontend.md rev 4: cyan / magenta / gold cycle).
_ACCENTS = ["var(--accent)", "var(--accent-2)", "var(--gold)"]


@register.filter
def game_image(game):
    """Static path of the game-evoking card image; falls back to the default.
    Images are placeholders the owner can swap (docs/frontend.md imagery rule)."""
    path = f"img/games/{game.slug}.jpg"
    return path if find(path) else "img/games/default.jpg"


@register.filter
def accent(counter0):
    return _ACCENTS[counter0 % len(_ACCENTS)]


# --- Vite bundle (docs/frontend.md → Build) -----------------------------------------
# `npm run build` in frontend/ writes static/dist/.vite/manifest.json. The tag maps an
# entry name to its hashed file. No manifest (bundle not built) → empty string, and the
# template simply leaves the 3D out — the page works without it (poster stays).
_VITE_MANIFEST = "dist/.vite/manifest.json"


@lru_cache(maxsize=1)
def _vite_manifest() -> dict:
    path = find(_VITE_MANIFEST)
    if not path:
        return {}
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


@register.simple_tag
def vite_asset(entry: str) -> str:
    """Static URL of a Vite entry, e.g. {% vite_asset "hero.js" %}; "" if not built."""
    if settings.DEBUG:
        _vite_manifest.cache_clear()  # pick up rebuilds while developing
    chunk = _vite_manifest().get(entry)
    return static(f"dist/{chunk['file']}") if chunk else ""


@register.simple_tag
def static_if_exists(path: str) -> str:
    """Static URL only when the file is actually shipped (e.g. the optional 3D model)."""
    return static(path) if find(path) else ""


@register.filter
def lookup(mapping, key):
    """{{ content.INVITE_STATUS|lookup:guest.status }} — dict access with a variable key."""
    return mapping.get(key, key) if hasattr(mapping, "get") else key


# --- Placeholders in content strings -------------------------------------------------
_PLACEHOLDER = re.compile(r"\{(\w+)\}")


@register.simple_tag
def fill(text, wrap="%s", **values):
    """Put values INTO a content string at its {placeholders}, in the right place.

    Usage:  {% fill content.REG_OK_CONFIRMED game=registration.game.name_ar %}
            {% fill content.VOTE_INSTR n=n_choices wrap='<b dir="ltr">%s</b>' %}

    Why not `|cut:"{n}"` plus the value after it? That deletes the placeholder and puts the
    value at the END of the sentence, which is wrong in Arabic wherever the placeholder is
    not the last word (e.g. "تم تأكيد تسجيلك في {game}!" ended up as "...في !game").

    - `text` is the trusted string from core/content.py; it is escaped anyway.
    - Each value is ESCAPED here (usernames, game names stay safe). Never mark user data safe.
    - `wrap` is a markup template written in OUR template (trusted); "%s" is replaced by the
      escaped value, so the existing markup around a value (<b>, <span class="num">) is kept.
    - A {name} with no matching value is left as it is, so a typo is visible, not silent.
    """
    text = str(text)
    out = []
    pos = 0
    for match in _PLACEHOLDER.finditer(text):
        out.append(conditional_escape(text[pos : match.start()]))
        name = match.group(1)
        if name in values:
            out.append(wrap.replace("%s", str(conditional_escape(values[name]))))
        else:
            out.append(conditional_escape(match.group(0)))
        pos = match.end()
    out.append(conditional_escape(text[pos:]))
    return mark_safe("".join(str(part) for part in out))
