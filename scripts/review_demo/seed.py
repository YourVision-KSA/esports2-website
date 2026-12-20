"""Demo data for local review (scripts/review_demo/start.sh). Fictional people only.

The demo superuser is `showcase`; its password is random (or DEMO_ADMIN_PASSWORD) and is
written to admin-password.txt next to this file, which git ignores.

Usage (from the repo root, with the showcase settings):
    python seed.py vote | registration | event
Writes the manage/badge/invite tokens to <stage>-tokens.json next to this file.
"""

import json
import os
import pathlib
import random
import secrets
import sys
from datetime import timedelta

import django

django.setup()

from django.contrib.auth import get_user_model  # noqa: E402
from django.core.management import call_command  # noqa: E402
from django.utils import timezone  # noqa: E402

from bracket import services as bracket_services  # noqa: E402
from bracket.draw import draw  # noqa: E402
from bracket.models import Match  # noqa: E402
from core.models import Game, SiteConfig  # noqa: E402
from invitations import services as invitation_services  # noqa: E402
from invitations.models import Invitation  # noqa: E402
from registration import services as registration_services  # noqa: E402
from registration.models import Registration  # noqa: E402
from voting import services as voting_services  # noqa: E402

HERE = pathlib.Path(__file__).parent
TOKENS = HERE / (os.environ["REVIEW_STAGE"] + "-tokens.json")
stage = sys.argv[1]
now = timezone.now()
day = timedelta(days=1)
rng = random.Random(2)

TAGS = [
    "Falcon_97",
    "NajdStorm",
    "RedSeaAce",
    "Saqr",
    "Nova_KSA",
    "Turbo_Q",
    "DuneRider",
    "Zephyr",
    "Khuzama",
    "PixelHawk",
    "Riyadh_GG",
    "Volt",
    "Sandstorm",
    "Orbit",
    "AlphaTuwaiq",
    "Mirage",
    "Jeddah_One",
    "Kite",
    "NightOwl_SA",
    "Comet",
    "Hijaz_Pro",
    "Rapid",
    "Oasis",
    "Blaze_11",
    "Diriyah",
    "Echo",
    "Summit",
    "Quartz",
    "ArabianFox",
    "Pulse",
    "Vertex",
    "Onyx",
    "Dhow",
    "Tempest",
    "Glide",
    "Sidra",
    "Harrier",
    "Aurora_K",
    "Flint",
    "Cobalt",
    "Tuwaiq_X",
    "Ember",
    "Lynx",
    "Halo_SA",
    "Drift",
    "Nimbus",
    "Rook",
    "Zenith",
]


def set_windows(vote, registration):
    cfg = SiteConfig.get_solo()
    cfg.archived = False
    cfg.vote_opens_at, cfg.vote_closes_at = vote
    cfg.registration_opens_at, cfg.registration_closes_at = registration
    cfg.save()


def load():
    return json.loads(TOKENS.read_text()) if TOKENS.exists() else {}


def save(data):
    TOKENS.write_text(json.dumps(data, indent=1))


if stage == "vote":
    call_command("seed_demo", verbosity=0)
    call_command("setup_roles", verbosity=0)
    User = get_user_model()
    User.objects.filter(username="showcase").delete()
    password = os.environ.get("DEMO_ADMIN_PASSWORD") or secrets.token_urlsafe(12)
    User.objects.create_superuser("showcase", "showcase@example.com", password)
    (HERE / "admin-password.txt").write_text(password + "\n")
    set_windows((now - day, now + 6 * day), (now + 14 * day, now + 21 * day))
    ids = list(Game.objects.values_list("pk", flat=True).order_by("pk"))
    weights = [9, 8, 6, 3, 2] + [1] * (len(ids) - 5)
    for n in range(240):
        picks = set()
        while len(picks) < 1:
            picks.add(rng.choices(ids, weights)[0])
        voting_services.cast_ballot(
            voter_token=f"showcase-voter-{n}",
            choice_ids=list(picks),
            turnstile_ok=True,
            ip=f"10.{n % 200}.{n // 200}.7",
            ua=f"showcase-agent-{n}",
            voter_name=f"زائر تجريبي {n}",
            voter_phone=f"+9665{n:08d}",
            voter_email=f"v{n}@example.com",
            has_team=n % 3 == 0,
            team_size=(2 + n % 4) if n % 3 == 0 else None,
        )
    save({})

elif stage == "registration":
    set_windows((now - 20 * day, now - 12 * day), (now - 2 * day, now + 6 * day))
    data = load()
    slugs = ["rocket-league", "fifa", "call-of-duty"]
    Game.objects.filter(slug__in=slugs).update(status=Game.Status.CONFIRMED)
    counts = {"rocket-league": 19, "fifa": 16, "call-of-duty": 11}  # 19 = 16 seats + 3 waiting
    n = 0
    for slug in slugs:
        game = Game.objects.get(slug=slug)
        for i in range(counts[slug]):
            reg, raw = registration_services.register(
                full_name=f"Demo Player {n + 1:02d}",
                phone=f"05{50000000 + n:08d}",
                email="",
                game=game,
                game_player_id=TAGS[n],
            )
            if slug == "rocket-league" and i == 0:
                data["manage_confirmed"] = raw
            if slug == "rocket-league" and i == 17:
                data["manage_waitlist"] = raw
            n += 1
    vip = Invitation.objects.create(
        guest_name="Dr. Guest Name",
        organization="Arab Open University",
        contact_email="guest@example.com",
        status=Invitation.Status.SENT,
    )
    data["vip"] = vip.token
    for kind, name, org, phone in [
        ("visitor", "Demo Visitor", "", "0561000001"),
        ("booth", "Demo Exhibitor", "Gaming Gear Co.", "0561000002"),
    ]:
        inv, created, emailed = invitation_services.register_attendee(
            kind=kind, full_name=name, phone=phone, email=f"{kind}@example.com", organization=org
        )
        data[kind] = inv.token
    save(data)

elif stage == "event":
    set_windows((now - 30 * day, now - 22 * day), (now - 12 * day, now - 2 * day))
    actor = get_user_model().objects.get(username="showcase")
    progress = {"rocket-league": 4, "fifa": 2, "call-of-duty": 1}  # rounds fully played
    for slug, rounds in progress.items():
        game = Game.objects.get(slug=slug)
        draw(game, seed=7, actor=actor)
        for rnd in range(1, rounds + 1):
            for match in Match.objects.filter(game=game, round=rnd).order_by("slot"):
                match.refresh_from_db()
                if match.status != Match.Status.PENDING or not (
                    match.player1_id and match.player2_id
                ):
                    continue
                if slug == "call-of-duty" and match.slot > 5:
                    continue  # leave part of the first round still to play
                winner = rng.choice([match.player1, match.player2])
                a, b = rng.choice([(3, 0), (3, 1), (3, 2), (2, 0), (2, 1)])
                bracket_services.enter_result(match, winner, f"{a}–{b}", actor)
    print(
        "matches:",
        Match.objects.count(),
        "done:",
        Match.objects.filter(status=Match.Status.DONE).count(),
    )

print(stage, "ok;", "confirmed regs:", Registration.objects.filter(status="confirmed").count())
