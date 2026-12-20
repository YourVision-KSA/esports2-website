"""Voter identity form (vote definition 2026-12-16: name, phone, email — one vote
per person). Labels come from core/content.py (CLAUDE.md rule 1); phone and email
normalization reuse the registration/attendance rules so the same person spelled
two ways cannot become two voters."""

from django import forms
from django.core.exceptions import ValidationError

from core.content import CONTENT
from registration.forms import _arabic_errors, _consent_label
from registration.models import normalize_phone


def normalize_email(raw: str) -> str:
    """One spelling per mailbox domain: IDNA + lower-case domain, local part as typed.

    The single rule for a voter's email, used by VoterForm.clean_email and by
    `erase_person --email`, so what the form stores and what erasure searches for cannot
    drift apart. Same rule as the attendance form (security review 2026-12-15): otherwise
    full-width or mixed-case domain spellings of one inbox would each get a fresh vote.
    The local part stays as typed; the unique constraint compares it without case (Lower
    in voting/models.py). Raises ValidationError when the domain cannot be encoded.
    The caller has already run Django's EmailValidator."""
    local, _, domain = raw.rpartition("@")
    try:
        domain = domain.encode("idna").decode("ascii").lower()
    except UnicodeError:
        raise ValidationError(CONTENT["ERR_EMAIL_INVALID"]) from None
    return f"{local}@{domain}"


class VoterForm(forms.Form):
    full_name = forms.CharField(max_length=120, label=CONTENT["REG_FIELD_NAME"])
    phone = forms.CharField(
        max_length=20,
        label=CONTENT["REG_FIELD_PHONE"],
        widget=forms.TextInput(
            attrs={"type": "tel", "inputmode": "tel", "dir": "ltr", "autocomplete": "tel"}
        ),
    )
    # Required here (unlike registration): the email is one of the two one-vote-per-person
    # keys. max_length matches the 254-char DB column (review 2026-12-09).
    email = forms.EmailField(max_length=254, label=CONTENT["VOTE_FIELD_EMAIL"])
    # VOTE-CONSENT, not REG-CONSENT: consent must name its purpose (PDPL Implementing
    # Regulation art. 11(1)(b)), and the vote's purpose is one vote per person, not
    # "organising the event" (privacy review 2026-12-20, task A2).
    consent = forms.BooleanField(label=CONTENT["VOTE_CONSENT"])
    # Team question (2026-12-16, asked on every ballot). team_size is required=False
    # at the field level because it is only required after «نعم» — clean() below
    # enforces that. Values map to Ballot.has_team/team_size in clean().
    has_team = forms.ChoiceField(
        choices=[("yes", CONTENT["VOTE_TEAM_YES"]), ("no", CONTENT["VOTE_TEAM_NO"])],
        widget=forms.RadioSelect,
        label=CONTENT["VOTE_TEAM_Q"],
    )
    # 2–5 covers the common esports team modes (duo … five-stack; max 5 — Hussein,
    # 2026-12-16). A choice list, not an IntegerField: the select needs no typed input
    # on mobile and the tampered-value error is already Arabic (_arabic_errors).
    team_size = forms.TypedChoiceField(
        coerce=int,
        empty_value=None,
        choices=[("", "—")] + [(n, str(n)) for n in range(2, 6)],
        required=False,
        label=CONTENT["VOTE_TEAM_SIZE"],
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            _arabic_errors(field)
        self.fields["email"].error_messages["invalid"] = CONTENT["ERR_EMAIL_INVALID"]
        self.fields["consent"].error_messages["required"] = CONTENT["ERR_CONSENT_REQUIRED"]
        self.fields["consent"].label = _consent_label("VOTE_CONSENT")
        self.fields["consent"].label_suffix = ""

    def clean_phone(self):
        try:
            return normalize_phone(self.cleaned_data["phone"])
        except ValidationError:
            raise ValidationError(CONTENT["ERR_PHONE_INVALID"]) from None

    def clean_email(self):
        """See normalize_email: one spelling per mailbox domain."""
        return normalize_email(self.cleaned_data["email"])

    def clean(self):
        """Resolve the team question: «نعم» requires the team size; «لا» discards any
        stray size (the size row is hidden by main.js but still posts without JS).
        Afterwards cleaned_data carries exactly what Ballot stores: has_team
        True/False and team_size int/None."""
        cleaned = super().clean()
        if cleaned.get("has_team") == "yes":
            cleaned["has_team"] = True
            if cleaned.get("team_size") is None and "team_size" not in self.errors:
                self.add_error("team_size", self.fields["team_size"].error_messages["required"])
        elif cleaned.get("has_team") == "no":
            cleaned["has_team"] = False
            cleaned["team_size"] = None
        return cleaned
