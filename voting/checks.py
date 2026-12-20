"""System checks for the vote (run by `manage.py check`, `migrate` and `runserver`)."""

from django.conf import settings
from django.core.checks import Error, register


@register()
def choices_per_ballot_is_one(app_configs, **kwargs):
    """The vote form (templates/voting/form.html) renders one radio group, so a ballot can
    carry exactly one game. Any other CHOICES_PER_BALLOT makes services.validate_choices
    refuse every ballot, which would close the vote without anyone noticing."""
    if getattr(settings, "CHOICES_PER_BALLOT", None) != 1:
        return [
            Error(
                f"CHOICES_PER_BALLOT is {getattr(settings, 'CHOICES_PER_BALLOT', None)!r}, "
                "but the vote page only offers radio buttons: it must be 1.",
                hint="Build checkboxes and the matching form error first, then change "
                "esports/settings/base.py and voting/checks.py together.",
                id="voting.E001",
            )
        ]
    return []
