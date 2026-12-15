"""Attendance form (/attend/): visitors and booth exhibitors register themselves
and get a printable badge. Labels come from core/content.py (CLAUDE.md rule 1).

The Arabic-error treatment is shared with the registration form on purpose: both
are public Arabic forms and USE_I18N is off, so Django's English defaults must
never show (QA 2026-12-07).
"""

from django import forms
from django.core.exceptions import ValidationError

from core.content import CONTENT
from registration.forms import _arabic_errors, _consent_label
from registration.models import normalize_phone

from .models import Invitation

KIND_CHOICES = [
    (Invitation.Kind.VISITOR, CONTENT["ATTEND_KIND_VISITOR"]),
    (Invitation.Kind.BOOTH, CONTENT["ATTEND_KIND_BOOTH"]),
]


class AttendanceForm(forms.Form):
    kind = forms.ChoiceField(
        choices=KIND_CHOICES,
        initial=Invitation.Kind.VISITOR,
        label=CONTENT["ATTEND_KIND_LABEL"],
        widget=forms.RadioSelect,
    )
    full_name = forms.CharField(max_length=120, label=CONTENT["REG_FIELD_NAME"])
    # Same phone widget as the registration form: numeric keypad, LTR digits.
    phone = forms.CharField(
        max_length=20,
        label=CONTENT["REG_FIELD_PHONE"],
        widget=forms.TextInput(
            attrs={"type": "tel", "inputmode": "tel", "dir": "ltr", "autocomplete": "tel"}
        ),
    )
    # Required here (unlike tournament registration): the badge link is delivered
    # by email, and ATTEND-DUP recovery can only re-send to a stored address.
    # max_length matches the 254-char DB column, so an oversized address is a form
    # error, not a DataError 500 (review 2026-12-09).
    email = forms.EmailField(max_length=254, label=CONTENT["ATTEND_FIELD_EMAIL"])
    organization = forms.CharField(
        max_length=120, required=False, label=CONTENT["ATTEND_FIELD_ORG"]
    )
    consent = forms.BooleanField(label=CONTENT["REG_CONSENT"])

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            _arabic_errors(field)
        self.fields["email"].error_messages["invalid"] = CONTENT["ERR_EMAIL_INVALID"]
        self.fields["consent"].error_messages["required"] = CONTENT["ERR_CONSENT_REQUIRED"]
        self.fields["consent"].label = _consent_label()
        # A tick box reads as a sentence, not as "label: value" — no trailing colon.
        self.fields["consent"].label_suffix = ""

    def clean_phone(self):
        try:
            return normalize_phone(self.cleaned_data["phone"])
        except ValidationError:
            raise ValidationError(CONTENT["ERR_PHONE_INVALID"]) from None

    def clean_email(self):
        """Store one spelling per mailbox domain. The per-address caps in
        invitations/services.py count and lock on this value, and Django's validator
        accepts domains that differ as strings but deliver to the same host — full-width
        letters, a soft hyphen anywhere, mixed case. Mail is sent to the IDNA form
        anyway, so each spelling was a fresh budget for the same inbox (security review
        2026-12-15). The local part is left as typed: the caps compare it without case."""
        local, _, domain = self.cleaned_data["email"].rpartition("@")
        try:
            domain = domain.encode("idna").decode("ascii").lower()
        except UnicodeError:
            raise ValidationError(CONTENT["ERR_EMAIL_INVALID"]) from None
        return f"{local}@{domain}"

    def clean(self):
        cleaned = super().clean()
        # A booth badge without the booth's name is useless at the door.
        # (Not when the field already failed its own check — an over-long name was
        # entered, so "enter the name" would be a second, false error: QA 2026-12-15.)
        if (
            cleaned.get("kind") == Invitation.Kind.BOOTH
            and "organization" not in self.errors
            and not cleaned.get("organization")
        ):
            self.add_error("organization", CONTENT["ATTEND_ERR_ORG"])
        return cleaned
