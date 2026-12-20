from django.apps import AppConfig


class VotingConfig(AppConfig):
    name = "voting"

    def ready(self):
        from . import checks  # noqa: F401  (registers the system check)
