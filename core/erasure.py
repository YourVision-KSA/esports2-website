"""Shared erasure rules for `purge_pii` (everyone, at the retention deadline) and
`erase_person` (one person, on request) — privacy review 2026-12-15.

Both keep the same things so brackets, counts and the audit trail survive: Player and
Registration rows (the bracket points at them), invitation rows (attendance counts),
AuditLog rows (who did what and when). Everything that identifies a person is replaced
with a neutral value built from the row's primary key, so a second run cannot collide
with a unique column and nothing links back to the person.

Nothing here prints or logs personal data.
"""

from django.contrib.admin.models import LogEntry
from django.contrib.contenttypes.models import ContentType

from core.models import AuditLog
from registration.models import new_checkin_token

# Keys inside AuditLog.before / .after that hold text a staff member TYPED (a removal or
# phone-release reason). Typed text can name a person or carry a phone number; the other
# keys hold object ids and status words. Add a key here if a new audit call stores typed
# text, and the end-of-life purge and erase_person will blank it too.
FREE_TEXT_AUDIT_KEYS = ("reason",)

INVITATION_SCRUB = {
    "guest_name": "purged",
    "organization": "",
    "contact_email": "",
    "contact_phone": "",
}


def anonymise_player(player) -> None:
    """Replace one Player's identifying fields (the check constraint allows the
    `purged-<pk>` phone). The manage hash becomes a value no real token hashes to, so the
    old manage link stops working; the badge token is replaced. Saves the row."""
    player.full_name = f"player-{player.pk}"
    player.phone = f"purged-{player.pk}"
    player.email = ""
    player.manage_token_hash = f"purged-{player.pk}"
    # The badge QR carries this token (stored in plain): a new value makes every printed
    # or forwarded badge read INVALID at the door.
    player.checkin_token = new_checkin_token()
    player.save(update_fields=["full_name", "phone", "email", "manage_token_hash", "checkin_token"])


def neutral_tag(player_pk: int) -> str:
    """What a gamer tag becomes when its owner is erased: brackets and print sheets show
    it where the tag was, so a played match keeps both sides."""
    return f"player-{player_pk}"


def blank_audit_free_text(queryset=None) -> int:
    """Blank typed free text in AuditLog.before/.after (keeps action, model, object id,
    actor, timestamps and every other key). Returns the number of rows changed."""
    rows = AuditLog.objects.all() if queryset is None else queryset
    changed = []
    for row in rows.iterator():
        dirty = False
        for field in ("before", "after"):
            value = getattr(row, field)
            if not isinstance(value, dict):
                continue
            for key in FREE_TEXT_AUDIT_KEYS:
                if value.get(key):
                    value[key] = ""
                    dirty = True
        if dirty:
            changed.append(row)
    if changed:
        AuditLog.objects.bulk_update(changed, ["before", "after"])
    return len(changed)


def anonymise_admin_history(models, object_ids_by_model=None) -> int:
    """The Django admin writes the model's __str__ (a name, a gamer tag) into
    django_admin_log.object_repr. Keep who/what/when; drop the name. With
    `object_ids_by_model` ({model: [pk, ...]}) only those objects' entries change."""
    types = ContentType.objects.get_for_models(*models)
    total = 0
    for model, content_type in types.items():
        entries = LogEntry.objects.filter(content_type=content_type)
        if object_ids_by_model is not None:
            ids = [str(pk) for pk in object_ids_by_model.get(model, ())]
            if not ids:
                continue
            entries = entries.filter(object_id__in=ids)
        total += entries.update(object_repr="purged", change_message="")
    return total
