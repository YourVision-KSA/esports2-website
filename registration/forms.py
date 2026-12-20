"""Registration form. Labels come from core/content.py (CLAUDE.md rule 1)."""

import copy

from django import forms
from django.core.exceptions import ValidationError
from django.utils.html import format_html

from core.content import CONTENT

from .models import normalize_phone


def _consent_label(key: str = "REG_CONSENT"):
    """The consent text (REG-CONSENT, or VOTE-CONSENT on the vote form) exactly as
    written, with «سياسة الخصوصية» linked to /privacy/ (new tab, so a half-filled form
    is not lost)."""
    text, link = CONTENT[key], CONTENT["PRIVACY_TITLE"]
    if link not in text:
        return text
    before, after = text.split(link, 1)
    return format_html(
        '{}<a href="/privacy/" target="_blank" rel="noopener">{}</a>{}', before, link, after
    )


def _arabic_errors(field: forms.Field) -> forms.Field:
    """Give a field Arabic error messages for every error a visitor can trigger.

    The site runs with USE_I18N = False (strings come from core/content.py, not gettext),
    so Django's built-in messages would show in English on this Arabic form. We override
    the field's own messages and the validators that carry their own English text.
    """
    field.error_messages["required"] = CONTENT["ERR_REQUIRED"]
    field.error_messages["invalid"] = CONTENT["ERR_INVALID_VALUE"]
    # ChoiceField reports a tampered value under its own key, and its default quotes
    # the value in English ("Select a valid choice. …") — team audit 2026-12-09.
    field.error_messages["invalid_choice"] = CONTENT["ERR_INVALID_VALUE"]
    # Copy first: Django shares validator instances between form instances.
    field.validators = [copy.copy(v) for v in field.validators]
    for validator in field.validators:
        code = getattr(validator, "code", "")
        if code == "max_length":
            # MaxLengthValidator formats its message with %(limit_value)s; ours uses {max}.
            validator.message = CONTENT["ERR_MAX_LENGTH"].replace("{max}", "%(limit_value)s")
        elif code == "null_characters_not_allowed":
            validator.message = CONTENT["ERR_INVALID_VALUE"]
        elif code == "invalid" and isinstance(field, forms.EmailField):
            validator.message = CONTENT["ERR_EMAIL_INVALID"]
    return field


class RegistrationForm(forms.Form):
    full_name = forms.CharField(max_length=120, label=CONTENT["REG_FIELD_NAME"])
    # type=tel + inputmode/autocomplete: numeric keypad and autofill on phones.
    # dir="ltr": digits and "+" read left-to-right even inside the RTL form.
    phone = forms.CharField(
        max_length=20,
        label=CONTENT["REG_FIELD_PHONE"],
        widget=forms.TextInput(
            attrs={"type": "tel", "inputmode": "tel", "dir": "ltr", "autocomplete": "tel"}
        ),
    )
    # max_length matches the 254-char DB column, so an oversized address is a form
    # error, not a DataError 500 (review 2026-12-09).
    email = forms.EmailField(required=False, max_length=254, label=CONTENT["REG_FIELD_EMAIL"])
    game_player_id = forms.CharField(max_length=80)  # label set per game in the view
    consent = forms.BooleanField(label=CONTENT["REG_CONSENT"])

    def __init__(self, *args, game=None, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            _arabic_errors(field)
        self.fields["email"].error_messages["invalid"] = CONTENT["ERR_EMAIL_INVALID"]
        self.fields["consent"].error_messages["required"] = CONTENT["ERR_CONSENT_REQUIRED"]
        self.fields["consent"].label = _consent_label()
        # A tick box reads as a sentence, not as "label: value" — no trailing colon.
        self.fields["consent"].label_suffix = ""
        if game and game.player_id_label_ar:
            self.fields["game_player_id"].label = game.player_id_label_ar
        else:
            # No per-game label set in admin: Arabic fallback from docs/content-ar.md
            # (PRINT-GAMERTAG), never an English literal.
            self.fields["game_player_id"].label = CONTENT["PRINT_GAMERTAG"]

    def clean_phone(self):
        try:
            return normalize_phone(self.cleaned_data["phone"])
        except ValidationError:
            # A phone-specific message, attached to the phone field (shown under it), so the
            # player knows which field is wrong and what format is expected.
            raise ValidationError(CONTENT["ERR_PHONE_INVALID"]) from None
