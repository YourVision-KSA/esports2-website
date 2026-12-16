"""Ballot review admin: bulk hold/count/invalidate, each action audit-logged
(docs/voting.md burst-detection workflow)."""

from django.contrib import admin

from core import audit
from core.admin import SupervisorSafeMixin

from .models import Ballot, BallotChoice


class ChoiceInline(admin.TabularInline):
    model = BallotChoice
    extra = 0
    can_delete = False
    readonly_fields = ("game",)

    def has_add_permission(self, request, obj=None):
        return False  # a choice added here would change the tally without an audit row


@admin.register(Ballot)
class BallotAdmin(SupervisorSafeMixin, admin.ModelAdmin):
    list_display = (
        "id",
        "voter_name",
        "status",
        "held_reason",
        "turnstile_passed",
        "asn",
        "created_at",
    )
    # "choices__game" gives the count of ballots per game (the admin's own result count).
    list_filter = ("status", "held_reason", "turnstile_passed", "choices__game")
    search_fields = ("ip_hash", "asn", "voter_name", "voter_phone", "voter_email")
    # Supervisor: status and counts only — no voter name/phone/email, token/IP/UA hash, ASN
    # or review signals, and none of the bulk actions below (core/admin.py
    # SupervisorSafeMixin removes them).
    supervisor_fields = (
        "id",
        "status",
        "held_reason",
        "invalidated_reason",
        "invalidated_by",
        "turnstile_passed",
        "created_at",
        "choices",
    )
    supervisor_search_fields = ()
    # Everything read-only: status moves ONLY through the bulk actions below, which write
    # the AuditLog (audit 2026-11-13, finding 12 — the change form used to let status be
    # edited with only Django's LogEntry as a trace).
    readonly_fields = (
        "token_hash",
        "voter_name",
        "voter_phone",
        "voter_email",
        "has_team",
        "team_size",
        "status",
        "held_reason",
        "invalidated_reason",
        "invalidated_by",
        "ip_hash",
        "ua_hash",
        "asn",
        "signals",
        "turnstile_passed",
        "created_at",
    )
    inlines = [ChoiceInline]
    actions = ["mark_counted", "mark_held", "mark_invalidated"]

    def has_add_permission(self, request):
        return False  # ballots are only created by voters

    def has_delete_permission(self, request, obj=None):
        return False  # invalidate instead (audited); deletion would change the tally silently

    def _bulk(self, request, queryset, status, action, reason=""):
        for ballot in queryset:
            audit.record(
                request.user,
                action,
                ballot,
                before={"status": ballot.status},
                after={"status": status, "reason": reason},
            )
        updates = {"status": status}
        if status == Ballot.Status.INVALIDATED:
            updates.update(invalidated_reason=reason or "staff_bulk", invalidated_by=request.user)
        queryset.update(**updates)

    @admin.action(description="Mark selected ballots COUNTED (audit-logged)")
    def mark_counted(self, request, queryset):
        self._bulk(request, queryset, Ballot.Status.COUNTED, "ballot.count")

    @admin.action(description="Mark selected ballots HELD (audit-logged)")
    def mark_held(self, request, queryset):
        self._bulk(request, queryset, Ballot.Status.HELD, "ballot.hold", "staff_review")

    @admin.action(description="INVALIDATE selected ballots (audit-logged)")
    def mark_invalidated(self, request, queryset):
        self._bulk(request, queryset, Ballot.Status.INVALIDATED, "ballot.invalidate", "staff_bulk")
