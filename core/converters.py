"""URL path converter for secret tokens (security review 2026-12-15).

Every token this site issues comes from secrets.token_urlsafe(), i.e. the characters
A-Z a-z 0-9 _ - and at most 32 of them. A path segment that is anything else cannot be a
real token, so the converter simply does not match it and the URL resolves to the same
themed 404 as an unknown token (docs/routes.md: uniform 404, no oracle). That also keeps
NUL bytes and megabyte-long segments away from the database layer, where a NUL byte
raised ValueError (a 500) before this.

Use ``<token:token>`` in a path. For tokens that arrive in a form field instead of the
URL, use core.security.is_token()."""

from django.urls import register_converter

from .security import TOKEN_PATTERN


class TokenConverter:
    regex = TOKEN_PATTERN

    def to_python(self, value: str) -> str:
        return value

    def to_url(self, value: str) -> str:
        return value


register_converter(TokenConverter, "token")
