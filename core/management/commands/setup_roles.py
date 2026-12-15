"""Create the staff groups with their narrow permissions (docs/product.md §2).

Roles: admin (superuser, created separately with createsuperuser),
referee (enter results), door (check in invitations), supervisor (read-only watcher).
Run once after migrate: python manage.py setup_roles
"""

from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand

ROLE_PERMS = {
    # Referees: /staff/results/ (needs change_match) and the read-only Match admin. Match
    # rows hold gamer tags only; result corrections in the admin are superuser-only
    # (bracket/admin.py). No access to players, invitations, ballots or settings.
    "referee": [
        ("bracket", "view_match"),
        ("bracket", "change_match"),
    ],
    # Door staff: ONLY the check-in page (/staff/checkin/). No admin model permission at
    # all — with view/change_invitation they could rewrite invitations in the admin and see
    # every VIP's contact details (audit 2026-11-13, finding 2). Re-run this command after
    # upgrading: group.permissions.set() replaces the old permissions.
    "door": [
        ("invitations", "checkin_invitation"),
    ],
    # Supervisor: watches the event in the Django admin and changes nothing. ONLY view_*
    # permissions — no add/change/delete and no custom permission, so /staff/results/ (needs
    # change_match), /staff/checkin/ and the two superuser-only print lists stay closed.
    # Contact details, tokens and network hashes are hidden by the admin classes themselves
    # (core/admin.py SupervisorSafeMixin), not by this list. No SiteConfig, OutboxEmail,
    # user or group permission. view_ballotchoice is there for the choices shown on a ballot.
    "supervisor": [
        ("core", "view_game"),
        ("core", "view_auditlog"),
        ("registration", "view_player"),
        ("registration", "view_registration"),
        ("voting", "view_ballot"),
        ("voting", "view_ballotchoice"),
        ("invitations", "view_invitation"),
        ("bracket", "view_match"),
    ],
}


class Command(BaseCommand):
    help = "Create staff groups: referee, door, supervisor (admins use superuser accounts)."

    def handle(self, *args, **options):
        for role, perms in ROLE_PERMS.items():
            group, _ = Group.objects.get_or_create(name=role)
            group.permissions.set(
                Permission.objects.get(content_type__app_label=app, codename=code)
                for app, code in perms
            )
            self.stdout.write(f"group '{role}': {len(perms)} permission(s)")
        self.stdout.write(self.style.SUCCESS("Roles ready."))
