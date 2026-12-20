"""Seed local development data: the candidate games and a vote-phase SiteConfig.

Game display names are DRAFT strings from docs/content-ar.md (the GAME-* rows)
pending the owner's wording and the vote result. Never run in production.
"""

from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db.models import ProtectedError
from django.utils import timezone

from core.models import Game, SiteConfig

GAMES = [
    # (slug, name_ar [DRAFT], name_en, platform, player-ID label [DRAFT])
    # 14 international tournament titles: PS5 or PC, plus Super Smash Bros. on Switch
    # (Hussein's call, 2026-12-16).
    ("rocket-league", "روكيت ليج", "Rocket League", "PS5", "معرّف Epic"),
    ("fifa", "فيفا", "EA SPORTS FC 26", "PS5", "معرّف EA"),
    ("call-of-duty", "كول أوف ديوتي", "Call of Duty: Black Ops 7", "PC", "معرّف Activision"),
    ("tekken", "تيكن", "Tekken 8", "PS5", "معرّف اللاعب"),
    ("valorant", "فالورانت", "Valorant", "PC", "معرّف Riot"),
    ("counter-strike-2", "كاونتر سترايك 2", "Counter-Strike 2", "PC", "معرّف Steam"),
    ("dota-2", "دوتا 2", "Dota 2", "PC", "معرّف Steam"),
    ("league-of-legends", "ليج أوف ليجيندز", "League of Legends", "PC", "معرّف Riot"),
    ("street-fighter-6", "ستريت فايتر 6", "Street Fighter 6", "PS5", "معرّف اللاعب"),
    ("fortnite", "فورتنايت", "Fortnite", "PC", "معرّف Epic"),
    ("overwatch-2", "أوفرواتش 2", "Overwatch 2", "PC", "معرّف Battle.net"),
    ("super-smash-bros", "سوبر سماش برذرز", "Super Smash Bros. Ultimate", "Switch", "معرّف اللاعب"),
    ("guilty-gear-strive", "قيلتي قير سترايف", "Guilty Gear -Strive-", "PS5", "معرّف اللاعب"),
    ("fatal-fury", "فيتل فيوري", "Fatal Fury: City of the Wolves", "PS5", "معرّف اللاعب"),
]

# Seeded once, later dropped from the list (2026-12-16). Removed from existing dev
# databases on re-seed; cancelled instead if ballots reference them.
RETIRED_SLUGS = ["pubg-mobile"]


class Command(BaseCommand):
    help = "Create candidate games and open the vote window (local dev only)."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("seed_demo is for local development only (DEBUG=True).")
        for order, (slug, name_ar, name_en, platform, label) in enumerate(GAMES):
            # update_or_create: the list above is the source of truth in dev, so a name
            # bumped to a newer edition (e.g. FC 26) reaches databases seeded earlier.
            # Local admin edits to these fields are overwritten on re-seed — dev only.
            game, created = Game.objects.update_or_create(
                slug=slug,
                defaults=dict(
                    name_ar=name_ar,
                    name_en=name_en,
                    platform=platform,
                    player_id_label_ar=label,
                    display_order=order,
                ),
            )
            self.stdout.write(f"{'created' if created else 'updated'}: {slug}")
        for slug in RETIRED_SLUGS:
            for game in Game.objects.filter(slug=slug):
                try:
                    game.delete()
                    self.stdout.write(f"removed: {slug}")
                except ProtectedError:
                    # Ballots reference it (BallotChoice.game is PROTECT): cancelling
                    # takes it off the ballot without touching cast votes.
                    Game.objects.filter(pk=game.pk).update(status=Game.Status.CANCELLED)
                    self.stdout.write(f"cancelled (has ballots): {slug}")
        cfg = SiteConfig.get_solo()
        now = timezone.now()
        cfg.vote_opens_at = now - timedelta(hours=1)
        cfg.vote_closes_at = now + timedelta(days=7)
        cfg.registration_opens_at = now + timedelta(days=14)
        cfg.registration_closes_at = now + timedelta(days=21)
        cfg.save()
        self.stdout.write(self.style.SUCCESS("Phase: VOTE (open for 7 days)."))
