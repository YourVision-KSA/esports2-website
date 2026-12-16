"""The read-only supervisor role (docs/product.md §2, docs/routes.md /staff/ rows).

A supervisor watches the event in the Django admin and changes nothing: names, gamer tags,
organisations, games, statuses, timestamps and counts — never a phone number, an email
address, a token or a link, and no way to confirm one by searching or filtering.

Every "must not" below was first proven reachable with the group in place but the admin
classes unchanged (view-only users can run custom admin actions, and any local field can
be used as a changelist filter in the URL). See docs/testing.md "Supervisor role".
"""

from io import StringIO

import pytest
from django.contrib.auth.models import Group, Permission, User
from django.core.management import call_command
from django.urls import reverse

from bracket.draw import draw
from bracket.models import Match
from conftest import fill_confirmed, make_player
from core.models import AuditLog, Game, OutboxEmail, SiteConfig
from invitations.models import Invitation
from registration.models import Player, Registration
from voting.models import Ballot, BallotChoice

pytestmark = pytest.mark.django_db

# Realistic, unique values: if one of these shows up in a supervisor's HTML the test fails.
PHONE = "+966501234567"
PLAYER_EMAIL = "player.private@example.com"
CHECKIN_TOKEN = "checkin-token-SECRET-aaaaaaaaaaaaaaaa"
MANAGE_HASH = "managehash-SECRET-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
VIP_EMAIL, VIP_PHONE = "vip.private@example.com", "0551230000"
VISITOR_EMAIL, VISITOR_PHONE = "visitor.private@example.com", "0552340000"
BOOTH_EMAIL, BOOTH_PHONE = "booth.private@example.com", "0553450000"
IP_HASH, UA_HASH, TOKEN_HASH = (
    "iphash-SECRET-" + "c" * 40,
    "uahash-SECRET-" + "d" * 40,
    "tokhash-" + "e" * 40,
)
ASN = 4242424
SIGNALS = {"burst": "signal-SECRET-marker"}
AUDIT_REASON = "reason-SECRET-phone-0509998888"
DRAW_SEED = "seed-SECRET-777"

INVITE_TOKENS = {
    Invitation.Kind.VIP: "invtoken-VIP-SECRET-aaaaaaaaaaaaaaaaaaaaaaaa",
    Invitation.Kind.VISITOR: "invtoken-VIS-SECRET-bbbbbbbbbbbbbbbbbbbbbbbb",
    Invitation.Kind.BOOTH: "invtoken-BTH-SECRET-cccccccccccccccccccccccc",
}
SECRETS = [
    PHONE,
    PLAYER_EMAIL,
    CHECKIN_TOKEN,
    MANAGE_HASH,
    VIP_EMAIL,
    VIP_PHONE,
    VISITOR_EMAIL,
    VISITOR_PHONE,
    BOOTH_EMAIL,
    BOOTH_PHONE,
    IP_HASH,
    UA_HASH,
    TOKEN_HASH,
    str(ASN),
    "signal-SECRET-marker",
    AUDIT_REASON,
    DRAW_SEED,
    *INVITE_TOKENS.values(),
    "/invite/",  # invite_url and badge links
]


@pytest.fixture
def roles():
    call_command("setup_roles", stdout=StringIO())


def login_as(client, role, username=None):
    user = User.objects.create_user(username or f"{role}1", password="x", is_staff=True)
    user.groups.add(Group.objects.get(name=role))
    client.force_login(user)
    return user


@pytest.fixture
def supervisor(client, roles):
    return login_as(client, "supervisor")


@pytest.fixture
def admin_client(client, django_user_model):
    django_user_model.objects.create_superuser("boss", password="x")
    client.login(username="boss", password="x")
    return client


@pytest.fixture
def seeded(db):
    """One of everything a supervisor can reach, carrying real-looking secrets."""
    game = Game.objects.create(
        slug="rocket-league",
        name_ar="روكيت ليج",
        name_en="Rocket League",
        status=Game.Status.CONFIRMED,
        seats=4,
    )
    player = make_player(
        1,
        full_name="سلمان الحربي",
        phone=PHONE,
        email=PLAYER_EMAIL,
        manage_token_hash=MANAGE_HASH,
        checkin_token=CHECKIN_TOKEN,
    )
    registration = Registration.objects.create(
        player=player,
        game=game,
        status=Registration.Status.CONFIRMED,
        game_player_id="Sal7man_RL",
    )
    from registration.models import RegistrationAttempt

    RegistrationAttempt.objects.create(
        ip_hash=IP_HASH,
        ua_hash=UA_HASH,
        game=game,
        outcome=RegistrationAttempt.Outcome.REGISTERED,
        registration=registration,
    )
    invitations = {}
    contacts = {
        Invitation.Kind.VIP: (VIP_EMAIL, VIP_PHONE),
        Invitation.Kind.VISITOR: (VISITOR_EMAIL, VISITOR_PHONE),
        Invitation.Kind.BOOTH: (BOOTH_EMAIL, BOOTH_PHONE),
    }
    for kind, token in INVITE_TOKENS.items():
        email, phone = contacts[kind]
        invitations[kind] = Invitation.objects.create(
            kind=kind,
            guest_name=f"ضيف {kind}",
            organization=f"جهة {kind}",
            contact_email=email,
            contact_phone=phone,
            token=token,
            status=Invitation.Status.SENT,
        )
    ballot = Ballot.objects.create(
        token_hash=TOKEN_HASH,
        ip_hash=IP_HASH,
        ua_hash=UA_HASH,
        asn=ASN,
        signals=SIGNALS,
        turnstile_passed=True,
    )
    BallotChoice.objects.create(ballot=ballot, game=game)
    AuditLog.objects.create(
        action="player.release_phone",
        model="registration.Player",
        object_id=str(player.pk),
        before={"status": "x"},
        after={"reason": AUDIT_REASON},
    )
    AuditLog.objects.create(
        action="bracket.draw",
        model="core.Game",
        object_id=game.slug,
        after={"seed": DRAW_SEED, "players": 4},
    )
    fill_confirmed(game, 3)  # three more players -> four, a full 4-player bracket
    draw(game, actor=None)
    return {
        "game": game,
        "player": player,
        "registration": registration,
        "invitations": invitations,
        "ballot": ballot,
        "match": Match.objects.filter(
            game=game, player1__isnull=False, player2__isnull=False, winner__isnull=True
        ).first(),
        "audit": AuditLog.objects.filter(action="player.release_phone").first(),
    }


def readable_urls(seeded):
    """Every list and detail page a supervisor must be able to open (and the secrets-free
    variants of them: history pages, a name search, a filtered list)."""
    urls = [
        "/staff/",
        "/staff/core/game/",
        f"/staff/core/game/{seeded['game'].pk}/change/",
        "/staff/registration/player/",
        f"/staff/registration/player/{seeded['player'].pk}/change/",
        f"/staff/registration/player/{seeded['player'].pk}/history/",
        "/staff/registration/registration/",
        f"/staff/registration/registration/{seeded['registration'].pk}/change/",
        "/staff/voting/ballot/",
        f"/staff/voting/ballot/{seeded['ballot'].pk}/change/",
        "/staff/bracket/match/",
        f"/staff/bracket/match/{seeded['match'].pk}/change/",
        "/staff/core/auditlog/",
        f"/staff/core/auditlog/{seeded['audit'].pk}/change/",
        "/staff/invitations/invitation/",
        "/staff/invitations/invitation/?kind__exact=visitor",
        "/staff/invitations/invitation/?kind__exact=booth",
        "/staff/registration/player/?q=%D8%B3%D9%84%D9%85%D8%A7%D9%86",
        "/staff/registration/registration/?q=Sal7man",
        "/staff/core/auditlog/?q=player",
        "/staff/voting/ballot/?status__exact=counted",
    ]
    for inv in seeded["invitations"].values():
        urls += [
            f"/staff/invitations/invitation/{inv.pk}/change/",
            f"/staff/invitations/invitation/{inv.pk}/history/",
        ]
    return urls


# ---------------------------------------------------------------- the group itself

VIEW_ONLY = {
    ("core", "view_game"),
    ("core", "view_auditlog"),
    ("registration", "view_player"),
    ("registration", "view_registration"),
    ("voting", "view_ballot"),
    ("voting", "view_ballotchoice"),
    ("invitations", "view_invitation"),
    ("bracket", "view_match"),
}


def perms_of(role):
    return set(
        Group.objects.get(name=role).permissions.values_list("content_type__app_label", "codename")
    )


def test_supervisor_group_holds_exactly_the_view_permissions(roles):
    assert perms_of("supervisor") == VIEW_ONLY
    assert all(code.startswith("view_") for _, code in perms_of("supervisor"))


def test_setup_roles_is_idempotent_and_leaves_referee_and_door_alone(roles):
    before = {r: perms_of(r) for r in ("referee", "door", "supervisor")}
    assert before["referee"] == {("bracket", "view_match"), ("bracket", "change_match")}
    assert before["door"] == {("invitations", "checkin_invitation")}
    call_command("setup_roles", stdout=StringIO())
    call_command("setup_roles", stdout=StringIO())
    assert {r: perms_of(r) for r in before} == before
    assert Group.objects.filter(name="supervisor").count() == 1
    assert Group.objects.count() == 3


def test_rerunning_setup_roles_takes_back_a_permission_added_by_hand(roles):
    """group.permissions.set() replaces: a stray grant on the group does not survive."""
    group = Group.objects.get(name="supervisor")
    group.permissions.add(Permission.objects.get(codename="change_player"))
    call_command("setup_roles", stdout=StringIO())
    assert perms_of("supervisor") == VIEW_ONLY


# ------------------------------------------------------------ what it can open


def test_supervisor_can_open_every_list_and_detail_page(client, supervisor, seeded):
    for url in readable_urls(seeded):
        response = client.get(url)
        assert response.status_code == 200, url


def test_no_secret_value_appears_on_any_page_a_supervisor_can_open(client, supervisor, seeded):
    """Phone, email, manage/badge/invitation tokens, invite and badge links, network
    hashes and free-text audit reasons: none of them in the HTML, anywhere."""
    for url in readable_urls(seeded):
        body = client.get(url).content.decode()
        for secret in SECRETS:
            assert secret not in body, f"{secret!r} leaked on {url}"


def test_control_the_admin_does_see_those_values(admin_client, seeded):
    """Makes the test above meaningful: the same pages DO carry the values for an admin."""
    player = seeded["player"]
    page = admin_client.get(f"/staff/registration/player/{player.pk}/change/").content.decode()
    assert PHONE in page and PLAYER_EMAIL in page and CHECKIN_TOKEN in page
    vip = seeded["invitations"][Invitation.Kind.VIP]
    page = admin_client.get(f"/staff/invitations/invitation/{vip.pk}/change/").content.decode()
    assert VIP_EMAIL in page and INVITE_TOKENS[Invitation.Kind.VIP] in page
    page = admin_client.get(f"/staff/voting/ballot/{seeded['ballot'].pk}/change/").content.decode()
    assert IP_HASH in page and str(ASN) in page
    audit = admin_client.get(f"/staff/core/auditlog/{seeded['audit'].pk}/change/").content.decode()
    assert AUDIT_REASON in audit


def test_supervisor_sees_names_tags_organisation_game_status_and_counts(client, supervisor, seeded):
    page = client.get(f"/staff/registration/player/{seeded['player'].pk}/change/").content.decode()
    assert "سلمان الحربي" in page and "Sal7man_RL" in page and "rocket-league" in page
    registrations = client.get("/staff/registration/registration/").content.decode()
    assert "Sal7man_RL" in registrations and "Confirmed" in registrations
    vip = seeded["invitations"][Invitation.Kind.VIP]
    page = client.get(f"/staff/invitations/invitation/{vip.pk}/change/").content.decode()
    assert vip.guest_name in page and vip.organization in page
    Game.objects.create(slug="fifa", name_ar="فيفا", name_en="FIFA")  # a filter needs 2+ games
    ballots = client.get("/staff/voting/ballot/").content.decode()
    assert "1 ballot" in ballots
    # the vote per game is one click away: the ballot list can be filtered by choice
    assert "choices__game__id__exact" in ballots
    matches = client.get("/staff/bracket/match/").content.decode()
    assert "Sal7man_RL" in matches or "tag1000" in matches


def test_ballot_list_filter_by_chosen_game_counts_the_vote(client, supervisor, seeded):
    game = seeded["game"]
    response = client.get(f"/staff/voting/ballot/?choices__game__id__exact={game.pk}")
    assert response.status_code == 200 and "1 ballot" in response.content.decode()


def test_supervisor_can_open_the_printed_bracket_which_is_public_data(client, supervisor, seeded):
    """/staff/print/bracket/ needs view_match only (gamer tags, as on the public tree)."""
    assert client.get("/staff/print/bracket/").status_code == 200


# ------------------------------------------------- what it must not open at all


@pytest.mark.parametrize(
    "url",
    [
        "/staff/core/siteconfig/",
        "/staff/core/outboxemail/",
        "/staff/core/tierstat/",
        "/staff/auth/user/",
        "/staff/auth/group/",
        "/staff/otp_totp/totpdevice/",
        "/staff/registration/player/add/",
        "/staff/registration/registration/add/",
        "/staff/invitations/invitation/add/",
        "/staff/voting/ballot/add/",
        "/staff/bracket/match/add/",
        "/staff/core/game/add/",
        "/staff/core/auditlog/add/",
        "/staff/print/players/",
        "/staff/print/vips/",
        "/staff/results/",
        "/staff/checkin/",
    ],
)
def test_supervisor_is_refused_everything_else(client, supervisor, seeded, url):
    assert client.get(url).status_code in (403, 404)


def test_supervisor_cannot_delete_anything(client, supervisor, seeded):
    for path, obj in [
        ("registration/player", seeded["player"]),
        ("registration/registration", seeded["registration"]),
        ("voting/ballot", seeded["ballot"]),
        ("bracket/match", seeded["match"]),
        ("core/game", seeded["game"]),
        ("invitations/invitation", seeded["invitations"][Invitation.Kind.VIP]),
        ("core/auditlog", seeded["audit"]),
    ]:
        url = f"/staff/{path}/{obj.pk}/delete/"
        assert client.get(url).status_code == 403, url
        assert client.post(url, {"post": "yes"}).status_code == 403, url
        assert type(obj).objects.filter(pk=obj.pk).exists()


def test_supervisor_cannot_change_anything_through_the_change_forms(client, supervisor, seeded):
    player, game = seeded["player"], seeded["game"]
    match, vip = seeded["match"], seeded["invitations"][Invitation.Kind.VIP]
    posts = {
        f"/staff/registration/player/{player.pk}/change/": {"full_name": "غيّرت"},
        f"/staff/core/game/{game.pk}/change/": {"name_ar": "غيّرت", "slug": game.slug},
        f"/staff/bracket/match/{match.pk}/change/": {
            "winner": match.player1_id,
            "score_text": "9-0",
        },
        f"/staff/invitations/invitation/{vip.pk}/change/": {"guest_name": "غيّرت", "kind": "vip"},
    }
    for url, data in posts.items():
        assert client.post(url, data).status_code == 403, url
    player.refresh_from_db(), game.refresh_from_db(), match.refresh_from_db(), vip.refresh_from_db()
    assert player.full_name == "سلمان الحربي" and game.name_ar == "روكيت ليج"
    assert match.winner_id is None and match.score_text == ""
    assert vip.guest_name != "غيّرت"
    assert not AuditLog.objects.filter(action__in=["player.change", "invitation.change"]).exists()


def test_game_list_is_not_editable_in_place_for_a_supervisor(client, supervisor, seeded):
    """GameAdmin.list_editable would let a view-only user post the changelist formset."""
    game = seeded["game"]
    body = client.get("/staff/core/game/").content.decode()
    assert 'name="form-0-status"' not in body
    client.post(
        "/staff/core/game/",
        {
            "form-TOTAL_FORMS": "1",
            "form-INITIAL_FORMS": "1",
            "form-0-id": str(game.pk),
            "form-0-status": "archived",
            "form-0-display_order": "99",
            "_save": "Save",
        },
    )
    game.refresh_from_db()
    assert game.status == Game.Status.CONFIRMED and game.display_order == 0


def test_a_staff_user_with_extra_change_permission_still_cannot_use_the_invitation_admin(
    client, roles, seeded
):
    """Defence in depth kept from audit 2026-11-13 finding 2: view_invitation shows names
    only, but add/change stay superuser-only whatever a group is given by mistake."""
    user = login_as(client, "supervisor", "mistake")
    user.user_permissions.add(
        Permission.objects.get(codename="change_invitation"),
        Permission.objects.get(codename="add_invitation"),
    )
    vip = seeded["invitations"][Invitation.Kind.VIP]
    url = f"/staff/invitations/invitation/{vip.pk}/change/"
    assert client.get("/staff/invitations/invitation/add/").status_code == 403
    page = client.get(url)
    assert page.status_code == 200 and VIP_EMAIL not in page.content.decode()
    assert (
        client.post(url, {"guest_name": "x", "kind": "vip", "status": "created"}).status_code == 403
    )
    vip.refresh_from_db()
    assert vip.status == Invitation.Status.SENT and vip.guest_name != "x"


# ------------------------------------------------- actions and exports are refused

ACTIONS = [
    ("registration/player", "export_csv"),
    ("registration/player", "regenerate_manage_link"),
    ("registration/player", "release_phone"),
    ("registration/player", "undo_checkin_action"),
    ("registration/registration", "export_csv"),
    ("registration/registration", "remove_registration"),
    ("voting/ballot", "mark_counted"),
    ("voting/ballot", "mark_held"),
    ("voting/ballot", "mark_invalidated"),
    ("invitations/invitation", "export_csv"),
    ("invitations/invitation", "mark_sent"),
    ("invitations/invitation", "revoke"),
    ("invitations/invitation", "undo_checkin"),
    ("core/outboxemail", "retry"),
    ("core/game", "delete_selected"),
    ("registration/player", "delete_selected"),
]


def _state(seeded):
    return (
        list(
            Player.objects.values_list("pk", "checked_in_at", "checkin_token", "manage_token_hash")
        ),
        list(Registration.objects.values_list("pk", "status", "waitlist_position")),
        list(Ballot.objects.values_list("pk", "status", "held_reason", "invalidated_reason")),
        list(Invitation.objects.values_list("pk", "status", "sent_at", "checked_in_at")),
        list(Game.objects.values_list("pk", "status")),
        AuditLog.objects.count(),
        OutboxEmail.objects.count(),
    )


@pytest.mark.parametrize("path,action", ACTIONS)
def test_every_admin_action_and_export_is_refused_for_a_supervisor(
    client, supervisor, seeded, path, action
):
    model = {
        "registration/player": Player,
        "registration/registration": Registration,
        "voting/ballot": Ballot,
        "invitations/invitation": Invitation,
        "core/outboxemail": OutboxEmail,
        "core/game": Game,
    }[path]
    OutboxEmail.objects.create(to_email="x@example.com", subject="s", status="failed")
    # Pre-set a state the actions would visibly change.
    Invitation.objects.filter(kind="vip").update(status="checked_in")
    Player.objects.update(checked_in_at="2026-12-01T10:00:00Z")
    before = _state(seeded)
    data = {
        "action": action,
        "_selected_action": [str(pk) for pk in model.objects.values_list("pk", flat=True)],
        "index": "0",
        "confirm": "yes",
        "reason": "supervisor tried this",
        "post": "yes",
    }
    response = client.post(f"/staff/{path}/", data)
    assert response["Content-Type"].split(";")[0] != "text/csv", "an export was served"
    assert "attachment" not in response.get("Content-Disposition", "")
    body = response.content.decode()
    for secret in SECRETS:
        assert secret not in body
    assert _state(seeded) == before
    assert not AuditLog.objects.filter(action__in=["export.csv", "ballot.hold"]).exists()


def test_the_action_menu_is_empty_for_a_supervisor_and_full_for_an_admin(
    client, supervisor, seeded, django_user_model
):
    from django.test import Client

    for path in [
        "registration/player",
        "registration/registration",
        "voting/ballot",
        "invitations/invitation",
    ]:
        assert 'name="action"' not in client.get(f"/staff/{path}/").content.decode(), path
    # An admin keeps every action (nothing was taken away from them).
    boss = django_user_model.objects.create_superuser("boss", password="x")
    admin_client = Client()
    admin_client.force_login(boss)
    admin_page = admin_client.get("/staff/invitations/invitation/").content.decode()
    assert "mark_sent" in admin_page and "export_csv" in admin_page


def test_admin_actions_still_work_for_an_admin(admin_client, seeded):
    ballot = seeded["ballot"]
    admin_client.post(
        "/staff/voting/ballot/",
        {"action": "mark_held", "_selected_action": [str(ballot.pk)], "index": "0"},
    )
    ballot.refresh_from_db()
    assert ballot.status == Ballot.Status.HELD
    assert AuditLog.objects.filter(action="ballot.hold").exists()
    export = admin_client.post(
        "/staff/registration/player/",
        {
            "action": "export_csv",
            "_selected_action": [str(seeded["player"].pk)],
            "index": "0",
        },
    )
    assert export["Content-Type"].startswith("text/csv") and PHONE in export.content.decode()
    assert AuditLog.objects.filter(action="export.csv").exists()


# ----------------------------------------------- searching and filtering for secrets

SEARCHES = [
    ("/staff/registration/player/", PHONE),
    ("/staff/registration/player/", PHONE[-9:]),
    ("/staff/registration/player/", PLAYER_EMAIL),
    ("/staff/registration/registration/", PHONE),
    ("/staff/registration/registration/", IP_HASH[:10]),
    ("/staff/voting/ballot/", IP_HASH),
    ("/staff/voting/ballot/", str(ASN)),
    ("/staff/invitations/invitation/", VIP_EMAIL),
    ("/staff/invitations/invitation/", VIP_EMAIL.split("@")[0]),
    ("/staff/invitations/invitation/", INVITE_TOKENS[Invitation.Kind.VIP]),
    ("/staff/core/auditlog/", AUDIT_REASON),
]


@pytest.mark.parametrize("url,term", SEARCHES)
def test_searching_a_secret_gives_no_match_signal_to_a_supervisor(
    client, supervisor, seeded, url, term
):
    """Indistinguishable from searching for nonsense: the same rows come back, so the
    count cannot confirm that the phone, email or token exists."""
    hit = client.get(url, {"q": term})
    miss = client.get(url, {"q": "zzz-no-such-value-zzz"})
    assert hit.status_code == miss.status_code == 200
    assert hit.context["cl"].result_count == miss.context["cl"].result_count
    assert hit.context["cl"].full_result_count == miss.context["cl"].full_result_count


@pytest.mark.parametrize("url,term", SEARCHES[:3] + SEARCHES[7:8])
def test_control_an_admin_does_find_rows_by_those_searches(admin_client, seeded, url, term):
    assert admin_client.get(url, {"q": term}).context["cl"].result_count >= 1


# Local fields are accepted as changelist filters straight from the URL
# (?phone__startswith=...) whether or not they are in list_filter, which would let a
# supervisor test a guess for a phone, an email or a token one prefix at a time.
URL_LOOKUPS = [
    ("/staff/registration/player/", "phone__startswith", PHONE[:6]),
    ("/staff/registration/player/", "phone", PHONE),
    ("/staff/registration/player/", "email__icontains", "player.private"),
    ("/staff/registration/player/", "checkin_token__startswith", CHECKIN_TOKEN[:5]),
    ("/staff/registration/player/", "manage_token_hash__startswith", MANAGE_HASH[:5]),
    ("/staff/registration/registration/", "player__phone__startswith", PHONE[:6]),
    ("/staff/registration/registration/", "player__email__icontains", "player.private"),
    ("/staff/registration/registration/", "attempts__ip_hash__startswith", IP_HASH[:5]),
    ("/staff/invitations/invitation/", "contact_email__icontains", "vip.private"),
    ("/staff/invitations/invitation/", "contact_phone__startswith", "0551"),
    ("/staff/invitations/invitation/", "token__startswith", "invtoken-VIP"),
    ("/staff/voting/ballot/", "ip_hash__startswith", IP_HASH[:5]),
    ("/staff/voting/ballot/", "ua_hash__startswith", UA_HASH[:5]),
    ("/staff/voting/ballot/", "token_hash__startswith", TOKEN_HASH[:5]),
    ("/staff/voting/ballot/", "asn", str(ASN)),
    ("/staff/voting/ballot/", "signals__burst__icontains", "SECRET"),
    ("/staff/core/auditlog/", "after__icontains", "SECRET"),
    ("/staff/core/auditlog/", "before__isnull", "False"),
]


@pytest.mark.parametrize("url,lookup,value", URL_LOOKUPS)
def test_a_secret_field_cannot_be_used_as_a_url_filter_by_a_supervisor(
    client, supervisor, seeded, url, lookup, value
):
    response = client.get(url, {lookup: value})
    assert response.status_code == 400  # refused outright, not "0 rows" vs "1 row"
    body = response.content.decode()
    assert "سلمان" not in body and "Sal7man" not in body


@pytest.mark.parametrize(
    "url,lookup,value", URL_LOOKUPS[:4] + URL_LOOKUPS[8:9] + URL_LOOKUPS[11:12]
)
def test_control_the_same_url_filters_do_match_for_an_admin(
    admin_client, seeded, url, lookup, value
):
    response = admin_client.get(url, {lookup: value})
    assert response.status_code == 200 and response.context["cl"].result_count >= 1


def test_every_model_field_a_supervisor_may_not_see_is_refused_as_a_filter(
    client, supervisor, seeded
):
    """Guard against a new model field being quietly filterable: for each admin that hides
    fields, every concrete field outside its supervisor_fields must answer 400."""
    from django.contrib import admin as dj_admin

    from core.admin import SupervisorSafeMixin

    checked = 0
    for model, model_admin in dj_admin.site._registry.items():
        if not isinstance(model_admin, SupervisorSafeMixin):
            continue
        opts = model._meta
        url = reverse(f"admin:{opts.app_label}_{opts.model_name}_changelist")
        for field in opts.concrete_fields:
            if field.name in model_admin.supervisor_fields:
                continue
            response = client.get(url, {f"{field.name}__isnull": "False"})
            assert response.status_code == 400, f"{opts.label}.{field.name} is filterable"
            checked += 1
    assert checked >= 15  # Player, Invitation, Ballot, AuditLog, Registration all hide some


# -------------------------------------------------------------- 2FA and unchanged roles


def test_the_supervisor_goes_through_the_same_totp_site_as_everyone(rf, supervisor):
    """In production admin.site is an OTPAdminSite (esports/urls.py): a password-only
    session is refused for staff, supervisor included; a verified one is let in."""
    from django_otp.admin import OTPAdminSite

    site = OTPAdminSite()
    request = rf.get("/staff/")
    request.user = supervisor
    supervisor.is_verified = lambda: False
    assert not site.has_permission(request)
    supervisor.is_verified = lambda: True
    assert site.has_permission(request)


def test_referee_and_door_are_exactly_as_before(client, roles, seeded):
    referee = login_as(client, "referee")
    assert client.get("/staff/results/").status_code == 200
    assert client.get("/staff/bracket/match/").status_code == 200
    for url in ["/staff/registration/player/", "/staff/core/auditlog/", "/staff/core/game/"]:
        assert client.get(url).status_code == 403
    # the referee can still change a match (the result-entry permission), not the supervisor
    assert referee.has_perm("bracket.change_match")
    client.logout()
    login_as(client, "door")
    assert client.get("/staff/checkin/").status_code == 200
    assert client.get("/staff/invitations/invitation/").status_code == 403
    assert client.get("/staff/bracket/match/").status_code == 403


def test_the_supervisor_cannot_use_result_entry_or_checkin_actions(client, supervisor, seeded):
    match = seeded["match"]
    vip = seeded["invitations"][Invitation.Kind.VIP]
    r = client.post("/staff/results/", {"match_id": match.pk, "winner_id": match.player1_id})
    assert r.status_code == 403
    r = client.post("/staff/checkin/", {"action": "confirm", "token": vip.token})
    assert r.status_code == 403
    vip.refresh_from_db(), match.refresh_from_db()
    assert vip.status == Invitation.Status.SENT and match.winner_id is None
    assert SiteConfig.objects.count() <= 1


# ---------------------------------------------------------------------------------
# Admins no role may open (security review 2026-12-15, L4)
# ---------------------------------------------------------------------------------


@pytest.mark.parametrize("model", ["outboxemail", "siteconfig"])
def test_outbox_and_siteconfig_stay_closed_even_if_a_group_is_misconfigured(
    client, roles, seeded, model
):
    """One mistaken grant in the Groups page must not open queued emails (they carry
    manage and badge links) or the phase settings: these two admins are superuser-only
    whatever permissions the user holds."""
    user = User.objects.create_user("misgranted", password="pw-misgranted-1", is_staff=True)
    user.user_permissions.set(
        Permission.objects.filter(content_type__app_label="core", codename__endswith=model)
    )
    client.force_login(user)
    assert client.get(reverse(f"admin:core_{model}_changelist")).status_code == 403
    assert f"/staff/core/{model}/" not in client.get(reverse("admin:index")).content.decode()


def test_outbox_and_siteconfig_still_open_for_an_admin(admin_client, seeded):
    for model in ("outboxemail", "siteconfig"):
        assert admin_client.get(reverse(f"admin:core_{model}_changelist")).status_code == 200
