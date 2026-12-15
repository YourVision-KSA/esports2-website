"""Attendance badges — visitors + booth exhibitors (/attend/, docs/testing.md,
attendance-badges spec 2026-12-09).

The critical properties:
  * a valid registration creates a SENT invitation and queues the badge email in the
    same transaction;
  * a repeat phone+kind NEVER shows the badge link again (typing someone's phone must
    not hand out their door credential) — the stored email gets it instead;
  * the DB constraint (uniq_active_attendee_phone), not application code, is what stops
    two concurrent posts from creating two badges.
"""

from datetime import timedelta
from io import StringIO

import pytest
from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone

from conftest import run_concurrently, set_phase
from core.content import CONTENT
from core.models import AuditLog, OutboxEmail
from core.phases import Phase
from invitations import services
from invitations.models import Invitation

pytestmark = pytest.mark.django_db

ATTEND = "/attend/"
PHONE = "0512345678"
NORMALIZED = "+966512345678"


def _post(client, **overrides):
    data = {
        "kind": "visitor",
        "full_name": "زائر تجريبي",
        "phone": PHONE,
        "email": "visitor@example.com",
        "organization": "",
        "consent": "on",
        "cf-turnstile-response": "token",
    }
    data.update(overrides)
    return client.post(ATTEND, data)


# ---------------------------------------------------------------------------------
# Happy path
# ---------------------------------------------------------------------------------


def test_attend_creates_sent_invitation_and_queues_email(client, phase_registration):
    response = _post(client)
    assert response.status_code == 200

    invitation = Invitation.objects.get()
    assert invitation.kind == Invitation.Kind.VISITOR
    assert invitation.status == Invitation.Status.SENT
    assert invitation.sent_at is not None
    assert invitation.contact_phone == NORMALIZED  # normalized like Player.phone

    email = OutboxEmail.objects.get()
    assert email.to_email == "visitor@example.com"
    assert invitation.badge_url() in email.body_text
    assert CONTENT["INVITE_KIND"]["visitor"] in email.body_text

    body = response.content.decode()
    assert invitation.badge_url() in body  # shown ONCE, to the person who registered
    assert CONTENT["ATTEND_SAVE_LINK"] in body
    assert CONTENT["ATTEND_WHATSAPP"] in body


def test_attend_booth_carries_the_org_and_registers(client, phase_registration):
    response = _post(client, kind="booth", organization="شركة الرؤية")
    assert response.status_code == 200
    invitation = Invitation.objects.get()
    assert invitation.kind == Invitation.Kind.BOOTH
    assert invitation.organization == "شركة الرؤية"


def test_attend_works_during_the_event_phase(client, phase_event):
    assert _post(client).status_code == 200
    assert Invitation.objects.count() == 1


# ---------------------------------------------------------------------------------
# Duplicates: email-only recovery, never an on-screen credential
# ---------------------------------------------------------------------------------


def test_attend_duplicate_phone_resends_email_only(client, phase_registration):
    _post(client)
    invitation = Invitation.objects.get()
    assert OutboxEmail.objects.count() == 1

    # Same phone again — even with a DIFFERENT typed email address. Within the resend
    # window nothing new is queued (anti-bombing, review 2026-12-09), but the page
    # still points the visitor at the stored inbox.
    response = _post(client, email="attacker@example.com", full_name="شخص آخر")
    assert response.status_code == 200
    assert Invitation.objects.count() == 1  # nothing new
    assert OutboxEmail.objects.count() == 1  # throttled: a link reached that inbox already

    body = response.content.decode()
    assert CONTENT["ATTEND_DUP"] in body
    assert invitation.token not in body  # the credential is never re-shown

    # Once the window has passed, the repeat queues one email — to the STORED address.
    # (The window is tracked twice: per badge on last_emailed_at and per address in
    # OutboxEmail rows — back both up past it.)
    OutboxEmail.objects.update(created_at=timezone.now() - timedelta(minutes=16))
    Invitation.objects.update(last_emailed_at=timezone.now() - timedelta(minutes=16))
    response = _post(client, email="attacker@example.com")
    assert response.status_code == 200
    emails = list(OutboxEmail.objects.order_by("pk"))
    assert len(emails) == 2
    assert emails[1].to_email == "visitor@example.com"  # never the attacker's typed one


def test_attend_duplicate_without_stored_email_gives_the_same_neutral_message(
    client, phase_registration
):
    """A staff-created row may have a phone but no email. Nothing is sent, and the
    page shows the same neutral ATTEND-DUP as when a re-send happened, so a repeat
    does not reveal whether the stored row has an address (review 2026-12-13)."""
    Invitation.objects.create(
        kind=Invitation.Kind.VISITOR,
        guest_name="زائر مكتبي",
        contact_phone=NORMALIZED,
        status=Invitation.Status.SENT,
    )
    response = _post(client)
    assert response.status_code == 200
    assert Invitation.objects.count() == 1
    assert not OutboxEmail.objects.exists()
    assert CONTENT["ATTEND_DUP"] in response.content.decode()


def test_attend_same_phone_can_hold_visitor_and_booth_badges(client, phase_registration):
    _post(client)
    _post(client, kind="booth", organization="بوث")
    assert Invitation.objects.count() == 2  # the constraint is per kind


def test_attend_revoked_badge_frees_the_phone(client, phase_registration):
    """Revoked rows sit outside the constraint AND the recovery lookup: a person whose
    badge staff revoked can register again and gets a fresh SENT badge (team audit
    2026-12-09 — pins the ~Q(status='revoked') half of uniq_active_attendee_phone)."""
    revoked = Invitation.objects.create(
        kind=Invitation.Kind.VISITOR,
        guest_name="بطاقة ملغاة",
        contact_phone=NORMALIZED,
        contact_email="old@example.com",
        status=Invitation.Status.REVOKED,
    )
    response = _post(client)
    assert response.status_code == 200
    fresh = Invitation.objects.exclude(pk=revoked.pk).get()
    assert fresh.status == Invitation.Status.SENT
    assert OutboxEmail.objects.get().to_email == "visitor@example.com"
    assert fresh.badge_url() in response.content.decode()  # a real creation, shown once


def test_attend_duplicate_recovery_skips_revoked_rows(client, phase_registration):
    """A revoked row and an active row may share one phone; the repeat must recover
    the ACTIVE one — emailing the revoked row's link would hand out a QR the door
    rejects (team audit 2026-12-09)."""
    Invitation.objects.create(
        kind=Invitation.Kind.VISITOR,
        guest_name="بطاقة ملغاة",
        contact_phone=NORMALIZED,
        contact_email="dead@example.com",
        status=Invitation.Status.REVOKED,
    )
    _post(client)  # creates the active row alongside the revoked one
    active = Invitation.objects.get(status=Invitation.Status.SENT)
    OutboxEmail.objects.update(created_at=timezone.now() - timedelta(minutes=16))
    Invitation.objects.update(last_emailed_at=timezone.now() - timedelta(minutes=16))

    response = _post(client, email="probe@example.com")
    assert response.status_code == 200
    assert Invitation.objects.count() == 2  # nothing new
    emails = list(OutboxEmail.objects.order_by("pk"))
    assert len(emails) == 2
    assert emails[1].to_email == "visitor@example.com"  # the active row's address
    assert active.token not in response.content.decode()


def test_attend_claiming_staff_created_row_promotes_it_to_sent(client, phase_registration):
    """A staff-created row still in CREATED collides with the self-service POST; the
    recovery path must promote it to SENT (like mark_sent) before emailing, or the
    emailed QR would read INVALID at the door (team audit 2026-12-09)."""
    row = Invitation.objects.create(
        kind=Invitation.Kind.VISITOR,
        guest_name="زائر مكتبي",
        contact_phone=NORMALIZED,
        contact_email="desk@example.com",
        status=Invitation.Status.CREATED,
    )
    response = _post(client, email="typed@example.com")
    assert response.status_code == 200
    assert Invitation.objects.count() == 1
    row.refresh_from_db()
    assert row.status == Invitation.Status.SENT
    assert row.sent_at is not None
    assert OutboxEmail.objects.get().to_email == "desk@example.com"  # never the typed one
    assert CONTENT["ATTEND_DUP"] in response.content.decode()
    # The status change is audited like every other one, with no staff actor.
    entry = AuditLog.objects.get(action="invitation.claim")
    assert entry.actor is None and entry.object_id == str(row.pk)
    assert entry.before == {"status": "created"} and entry.after == {"status": "sent"}


def test_attend_resend_window_is_per_badge_not_per_inbox(client, phase_registration):
    """Two badges share one inbox. A fresh email about badge B must not swallow badge
    A's resend: the window keys on A's own last_emailed_at (team audit 2026-12-09).
    Only A's clock is moved here, so the old per-address rule would fail this test."""
    _post(client)  # badge A
    Invitation.objects.update(last_emailed_at=timezone.now() - timedelta(minutes=16))
    _post(client, phone="0512345679")  # badge B, same inbox, emailed just now
    assert OutboxEmail.objects.count() == 2
    assert _post(client).status_code == 200  # A's phone again
    assert OutboxEmail.objects.count() == 3
    # ...and B, emailed a moment ago, gets nothing on its own repeat.
    assert _post(client, phone="0512345679").status_code == 200
    assert OutboxEmail.objects.count() == 3


def test_attend_overlong_organization_shows_one_error(client, phase_registration):
    """An over-long booth name is a length error only — not also "enter the name"."""
    response = _post(client, kind="booth", organization="ش" * 200)
    errors = response.context["form"].errors["organization"]
    assert len(errors) == 1 and CONTENT["ATTEND_ERR_ORG"] not in errors
    assert not Invitation.objects.exists()


def test_attend_staff_row_without_email_is_not_promoted(client, phase_registration):
    """A CREATED row with no address is one staff are holding back: nobody can receive
    its badge, so a stranger typing its phone must not activate it (security review
    2026-12-15). The page is the same neutral one."""
    row = Invitation.objects.create(
        kind=Invitation.Kind.BOOTH,
        guest_name="جناح محجوز",
        organization="شركة",
        contact_phone=NORMALIZED,
        status=Invitation.Status.CREATED,
    )
    response = _post(client, kind="booth", organization="شركة", email="stranger@example.com")
    assert response.status_code == 200
    assert CONTENT["ATTEND_DUP"] in response.content.decode()
    row.refresh_from_db()
    assert row.status == Invitation.Status.CREATED and row.sent_at is None
    assert not OutboxEmail.objects.exists()
    assert not AuditLog.objects.filter(action="invitation.claim").exists()


@pytest.mark.parametrize(
    "spelling",
    [
        "victim@EXAMPLE.com",
        "victim@ｅｘａｍｐｌｅ.com",  # full-width letters
        "victim@ex\u00adample.com",  # soft hyphen
    ],
)
@override_settings(ATTEND_EMAILS_PER_ADDRESS=1)
def test_attend_email_cap_holds_across_domain_spellings(client, phase_registration, spelling):
    """Every spelling of a domain that delivers to the same host is stored as one
    address, so it shares one budget (security review 2026-12-15: each spelling used to
    be a fresh budget for the same inbox)."""
    assert _post(client, email="victim@example.com").status_code == 200
    response = _post(client, email=spelling, phone="0512345679")
    assert response.status_code == 200
    assert set(Invitation.objects.values_list("contact_email", flat=True)) == {"victim@example.com"}
    assert OutboxEmail.objects.count() == 1  # the second badge was created, not emailed


@pytest.mark.concurrency
@pytest.mark.django_db(transaction=True)
def test_attend_duplicate_phone_race(phase_registration):
    """Two simultaneous registrations with one phone → exactly one row; the DB
    constraint decides, whatever the interleaving."""

    def submit():
        return services.register_attendee(
            kind=Invitation.Kind.VISITOR,
            full_name="زائر",
            phone=NORMALIZED,
            email="visitor@example.com",
        )

    results = run_concurrently(submit, submit)
    assert [exc for _, exc in results] == [None, None]
    assert Invitation.objects.count() == 1
    assert sum(1 for (_, created, _emailed), _exc in results if created) == 1


@pytest.mark.concurrency
@pytest.mark.django_db(transaction=True)
@override_settings(ATTEND_PER_EMAIL=2)
def test_attend_email_cap_race(phase_registration):
    """Parallel registrations with one address and different phones never push the
    address past ATTEND_PER_EMAIL: the advisory lock serialises the count."""

    def submit(n):
        def run():
            return services.register_attendee(
                kind=Invitation.Kind.VISITOR,
                full_name="زائر",
                phone=f"+96651234567{n}",
                email="shared@example.com",
            )

        return run

    results = run_concurrently(*(submit(n) for n in range(5)))
    assert Invitation.objects.count() == 2
    refused = [exc for _, exc in results if exc is not None]
    assert len(refused) == 3
    assert all(isinstance(exc, services.EmailLimitReached) for exc in refused)


# ---------------------------------------------------------------------------------
# Per-address limits: no inbox bombing with new phone numbers (review 2026-12-13)
# ---------------------------------------------------------------------------------


@override_settings(ATTEND_EMAILS_PER_ADDRESS=2)
def test_attend_new_phones_cannot_bomb_one_inbox(client, phase_registration):
    """Typing a victim's address with a new phone each time creates badges, but the
    address gets at most ATTEND_EMAILS_PER_ADDRESS badge emails per window. The
    registrant still sees their own link; the page claims an email only when one
    was queued."""
    for n in range(4):
        response = _post(client, phone=f"051234567{n}", email="Victim@Example.com")
        assert response.status_code == 200
        invitation = Invitation.objects.order_by("-pk").first()
        body = response.content.decode()
        assert invitation.badge_url() in body  # the person who registered keeps the link
        assert (CONTENT["ATTEND_EMAILED"] in body) == (n < 2)

    assert Invitation.objects.count() == 4
    assert OutboxEmail.objects.count() == 2  # case-insensitive: one inbox, one budget

    # A new window gives the address a new budget.
    OutboxEmail.objects.update(created_at=timezone.now() - timedelta(minutes=16))
    _post(client, phone="0512345679", email="victim@example.com")
    assert OutboxEmail.objects.count() == 3


@override_settings(ATTEND_PER_EMAIL=2)
def test_attend_active_badges_per_address_are_capped(client, phase_registration):
    assert _post(client, phone="0512345670").status_code == 200
    assert _post(client, phone="0512345671").status_code == 200
    response = _post(client, phone="0512345672")
    assert response.status_code == 429
    assert CONTENT["ATTEND_EMAIL_LIMIT"] in response.content.decode()
    assert Invitation.objects.count() == 2

    # Revoked badges and staff-made VIP invitations do not count against the cap.
    Invitation.objects.filter(contact_phone="+966512345670").update(
        status=Invitation.Status.REVOKED
    )
    Invitation.objects.create(guest_name="ضيف", contact_email="visitor@example.com")
    assert _post(client, phone="0512345672").status_code == 200


# ---------------------------------------------------------------------------------
# Form validation
# ---------------------------------------------------------------------------------


def test_attend_booth_requires_org(client, phase_registration):
    response = _post(client, kind="booth", organization="")
    assert response.status_code == 200
    assert CONTENT["ATTEND_ERR_ORG"] in response.content.decode()
    assert not Invitation.objects.exists()


def test_attend_email_required_and_phone_validated(client, phase_registration):
    response = _post(client, email="")
    assert CONTENT["ERR_REQUIRED"] in response.content.decode()
    response = _post(client, phone="12345")
    assert CONTENT["ERR_PHONE_INVALID"] in response.content.decode()
    assert not Invitation.objects.exists()


# ---------------------------------------------------------------------------------
# Gates: phase, privacy notice, Turnstile
# ---------------------------------------------------------------------------------


@pytest.mark.parametrize("phase", [Phase.PRE, Phase.VOTE, Phase.PERMITS])
def test_attend_closed_before_registration(client, db, phase):
    set_phase(phase)
    assert CONTENT["PHASE_SOON"] in client.get(ATTEND).content.decode()
    assert _post(client).status_code == 403
    assert not Invitation.objects.exists()


def test_attend_closed_after_archive(client, db):
    set_phase(Phase.ARCHIVE)
    assert CONTENT["ATTEND_CLOSED"] in client.get(ATTEND).content.decode()
    assert _post(client).status_code == 403


@pytest.mark.real_privacy_notice
def test_attend_requires_privacy_notice(client, phase_registration):
    """Personal data is never collected under an unfinished privacy notice (audit
    2026-11-13, finding 4) — same gate as tournament registration."""
    assert CONTENT["ATTEND_CLOSED"] in client.get(ATTEND).content.decode()
    assert _post(client).status_code == 403
    assert not Invitation.objects.exists()


@pytest.mark.parametrize("verdict", [False, None])
def test_attend_turnstile_rejected(client, phase_registration, monkeypatch, verdict):
    monkeypatch.setattr("core.turnstile.verify", lambda token, ip="": verdict)
    response = _post(client)
    assert response.status_code == 400
    assert CONTENT["ERR_RETRY"] in response.content.decode()
    assert not Invitation.objects.exists()


# ---------------------------------------------------------------------------------
# Badge page labels + door check-in
# ---------------------------------------------------------------------------------


def _attendee(kind=Invitation.Kind.VISITOR, **kwargs):
    invitation, _created, _emailed = services.register_attendee(
        kind=kind,
        full_name=kwargs.pop("full_name", "زائر تجريبي"),
        phone=kwargs.pop("phone", NORMALIZED),
        email=kwargs.pop("email", "visitor@example.com"),
        **kwargs,
    )
    return invitation


def test_visitor_booth_badge_labels(client, db):
    visitor = _attendee()
    booth = _attendee(kind=Invitation.Kind.BOOTH, phone="+966512345679", organization="شركة الرؤية")

    body = client.get(f"/invite/{visitor.token}/badge/").content.decode()
    assert CONTENT["BADGE_VISITOR"] in body and "badge--visitor" in body

    body = client.get(f"/invite/{booth.token}/badge/").content.decode()
    assert CONTENT["BADGE_BOOTH"] in body and "badge--booth" in body
    assert "شركة الرؤية" in body  # the booth's name prints on its badge


def test_vip_badge_keeps_the_guest_label(client, db):
    vip = Invitation.objects.create(
        guest_name="ضيف مهم", status=Invitation.Status.SENT, contact_email="vip@example.com"
    )
    body = client.get(f"/invite/{vip.token}/badge/").content.decode()
    assert CONTENT["BADGE_GUEST"] in body and "badge--vip" in body


def test_visitor_checkin_at_door(db):
    """A self-registered badge rides the existing door machinery: born SENT, so it
    checks in once; the second scan reports ALREADY."""
    actor = User.objects.create_user("door1", password="x", is_staff=True)
    invitation = _attendee()

    result, checked = services.check_in(invitation.token, actor)
    assert result == services.CheckInResult.OK
    assert checked.status == Invitation.Status.CHECKED_IN

    result, _ = services.check_in(invitation.token, actor)
    assert result == services.CheckInResult.ALREADY


@override_settings(ATTEND_PER_NETWORK_10MIN=1)
def test_attend_network_flood_limited(client, phase_registration):
    """App-side ceiling (invitations/abuse.py): holds even without the Cloudflare rule.
    Over the limit, a verified POST gets 429 and creates nothing."""
    assert _post(client).status_code == 200
    response = _post(client, phone="0512345679")
    assert response.status_code == 429
    assert CONTENT["REG_RATE_LIMITED"] in response.content.decode()
    assert Invitation.objects.count() == 1  # the refused POST created nothing


@override_settings(ATTEND_PER_NETWORK_10MIN=1)
def test_attend_junk_posts_do_not_use_up_the_network_budget(
    client, phase_registration, monkeypatch
):
    """Visitors at the venue share one NAT. Invalid forms and failed Turnstile posts
    must not count, or one person could lock everybody out with junk (review
    2026-12-13)."""
    for _ in range(5):
        assert _post(client, phone="").status_code == 200  # invalid form
    with monkeypatch.context() as patched:
        patched.setattr("core.turnstile.verify", lambda token, ip="": False)
        for _ in range(5):
            assert _post(client).status_code == 400  # failed challenge

    assert _post(client).status_code == 200  # the real visitor still gets through
    assert Invitation.objects.count() == 1


@override_settings(ATTEND_PHONE_ATTEMPTS_PER_DAY=2)
def test_attend_phone_probing_limited(client, phase_registration):
    """POSTs naming one phone are capped per day (invitations/abuse.py, team audit
    2026-12-09): one number cannot be replayed all day. The 429 is the same generic
    rate-limit page whether or not the number is registered."""
    assert _post(client).status_code == 200
    assert _post(client).status_code == 200  # second POST (the duplicate) still passes
    response = _post(client)
    assert response.status_code == 429
    assert CONTENT["REG_RATE_LIMITED"] in response.content.decode()


@override_settings(ATTEND_CREATED_PER_NETWORK_DAY=1)
def test_attend_daily_network_creation_ceiling(client, phase_registration):
    """Verified POSTs per network are capped per day: one network cannot mint badge
    rows all day at the 10-minute flood rate (team audit 2026-12-09)."""
    assert _post(client).status_code == 200
    response = _post(client, phone="0512345679", email="second@example.com")
    assert response.status_code == 429
    assert Invitation.objects.count() == 1  # the refused POST created nothing


@override_settings(ATTEND_EMAILS_PER_ADDRESS_DAY=2)
def test_attend_email_bombing_capped_per_address(client, phase_registration):
    """Rotating fresh phone numbers past the unique constraint must not bomb one typed
    inbox past the DAILY budget (team audit 2026-12-09; the 15-minute window budget is
    test_attend_new_phones_cannot_bomb_one_inbox): the row is still created and the
    badge link still shown — only the email is skipped."""
    last = None
    for phone in ("0512345671", "0512345672", "0512345673"):
        last = _post(client, phone=phone, email="victim@example.com")
        assert last.status_code == 200
        # Step past the 15-minute window so only the DAILY budget is exercised.
        OutboxEmail.objects.update(created_at=timezone.now() - timedelta(minutes=16))
    assert Invitation.objects.count() == 3
    assert OutboxEmail.objects.count() == 2  # the third registration emailed nothing
    body = last.content.decode()
    assert Invitation.objects.order_by("pk").last().badge_url() in body  # still on screen
    assert CONTENT["ATTEND_EMAILED"] not in body  # and the page doesn't claim an email


# ---------------------------------------------------------------------------------
# The page the QR and email link open: worded per kind (review 2026-12-13)
# ---------------------------------------------------------------------------------


def test_attendee_invite_page_is_an_entry_pass_not_a_vip_invitation(client, db):
    visitor = _attendee()
    booth = _attendee(kind=Invitation.Kind.BOOTH, phone="+966512345679", organization="شركة الرؤية")

    for invitation, label in ((visitor, "زائر"), (booth, CONTENT["INVITE_KIND"]["booth"])):
        body = client.get(f"/invite/{invitation.token}/").content.decode()
        assert "VIP INVITATION" not in body
        assert CONTENT["INVITE_TITLE"] not in body
        assert CONTENT["INVITE_BODY"] not in body
        assert "ENTRY PASS" in body and f"pass--{invitation.kind}" in body
        assert label in body


def test_vip_invite_page_is_unchanged(client, db):
    vip = Invitation.objects.create(guest_name="ضيف مهم", status=Invitation.Status.SENT)
    body = client.get(f"/invite/{vip.token}/").content.decode()
    assert "VIP INVITATION" in body and "pass--vip" in body
    assert CONTENT["INVITE_TITLE"] in body
    assert "ENTRY PASS" not in body


def test_attend_success_page_shows_no_template_comments(client, phase_registration):
    """A multi-line {# #} is not a Django comment: it leaked a developer note onto the
    public success page (review 2026-12-13)."""
    body = _post(client).content.decode()
    assert "{#" not in body and "#}" not in body
    assert "DEC-18" not in body


def test_attend_overlong_email_is_a_form_error_not_a_500(client, phase_registration):
    """A valid-format address longer than the 254-char column must fail in the form
    (Arabic message), never as a database DataError (review 2026-12-09) — and the
    message really is the Arabic one, not Django's English default (team audit
    2026-12-09)."""
    response = _post(client, email=("a" * 250) + "@example.com")
    assert response.status_code == 200
    assert not Invitation.objects.exists()
    body = response.content.decode()
    assert CONTENT["ERR_MAX_LENGTH"].replace("{max}", "254") in body
    assert "Ensure this value" not in body  # MaxLengthValidator's English default


def test_attend_rejects_non_public_kind_in_arabic(client, phase_registration):
    """kind is visitor/booth only — vip badges are staff-created (docs/data-model.md).
    A tampered radio value must fail with the Arabic message, never Django's English
    invalid_choice default (team audit 2026-12-09)."""
    response = _post(client, kind="vip")
    assert response.status_code == 200
    assert not Invitation.objects.exists()
    body = response.content.decode()
    assert CONTENT["ERR_INVALID_VALUE"] in body
    assert "Select a valid choice" not in body  # ChoiceField's English default


def test_staff_can_record_multiple_visitors_without_phones(db):
    """The constraint exempts empty phones: walk-ins recorded by staff in the admin
    have no phone, and two of them must not collide (review 2026-12-09)."""
    for name in ("زائر ١", "زائر ٢"):
        Invitation.objects.create(
            kind=Invitation.Kind.VISITOR, guest_name=name, status=Invitation.Status.SENT
        )
    assert Invitation.objects.count() == 2


def test_purge_pii_scrubs_active_attendees(db):
    """Regression (review 2026-12-09): the end-of-life purge blanks every
    contact_phone in one UPDATE; with 2+ active visitor badges that must not trip
    uniq_active_attendee_phone and roll the whole purge back."""
    _attendee()
    _attendee(phone="+966512345679", email="second@example.com")
    set_phase(Phase.ARCHIVE)
    call_command("purge_pii", "--yes", stdout=StringIO())
    assert Invitation.objects.count() == 2
    assert not Invitation.objects.exclude(contact_phone="").exists()
    assert not Invitation.objects.exclude(guest_name="purged").exists()


def test_vip_print_list_excludes_attendees(client, db):
    Invitation.objects.create(
        guest_name="VIP-GUEST", status=Invitation.Status.SENT, contact_email="v@example.com"
    )
    _attendee(full_name="SELF-REGISTERED")
    admin = User.objects.create_superuser("boss", password="x")
    client.force_login(admin)
    body = client.get("/staff/print/vips/").content.decode()
    assert "VIP-GUEST" in body
    assert "SELF-REGISTERED" not in body


# ---------------------------------------------------------------- home page entry point


@pytest.mark.parametrize("phase", [Phase.REGISTRATION, Phase.EVENT])
def test_home_links_to_attend_while_it_is_open(client, phase):
    """Without a link on the home page nobody could find /attend/ (check 2026-12-14)."""
    set_phase(phase)
    response = client.get("/")
    assert 'href="/attend/"' in response.content.decode()
    assert "Set-Cookie" not in response.headers  # the cached page keeps no visitor state


@pytest.mark.parametrize("phase", [Phase.PRE, Phase.VOTE, Phase.PERMITS, Phase.ARCHIVE])
def test_home_hides_the_attend_link_outside_its_window(client, phase):
    set_phase(phase)
    assert 'href="/attend/"' not in client.get("/").content.decode()


def test_home_hides_the_attend_link_while_the_privacy_notice_is_incomplete(client, monkeypatch):
    """Same gate as the view: the link must never lead to the closed page."""
    monkeypatch.setattr("core.privacy.unfilled_placeholders", lambda: [("PRIVACY-X", "[x]")])
    set_phase(Phase.REGISTRATION)
    assert 'href="/attend/"' not in client.get("/").content.decode()
