"""Ballot review admin: bulk hold/count/invalidate, each action audit-logged
(docs/voting.md burst-detection workflow)."""

from django.contrib import admin, messages
from django.db import IntegrityError, transaction

from core import audit
from core.admin import SupervisorSafeMixin

from .models import Ballot, BallotChoice
from .services import has_counted_twin, lock_identity


class _Skip(Exception):
    """Leave this row unchanged (raised inside its transaction, caught in _bulk)."""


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
    # has_team / team_size: the team answer (Unknown = ballot cast before the question).
    # Not in supervisor_fields, so the supervisor's list does not offer them (and a
    # has_team= lookup typed into the URL is refused).
    list_filter = (
        "status",
        "held_reason",
        "turnstile_passed",
        "has_team",
        "team_size",
        "choices__game",
    )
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
        """Move each selected ballot to `status`, one transaction per row: the lock, the
        check, the update and its audit row commit together or not at all.

        A row that would break the one-vote-per-person rule is skipped, not forced: no
        change and no audit row for it, and ONE warning at the end names how many and
        their ids (never a phone or email). Two cases:
          * the database refuses it (IntegrityError): re-counting or re-holding a solved
            ballot whose identity another live solved ballot now holds;
          * counting a ballot while another COUNTED ballot has the same phone or email
            (has_counted_twin): the constraints do not cover unsolved ballots.
        Rows are handled one by one, oldest first, so two unsolved twins selected
        together count only the first.

        Per row: take the identity lock (services.lock_identity, the same lock
        cast_ballot takes), re-read the row, THEN check for a counted twin, then write.
        So a voter's ballot being counted at the same moment is either committed before
        the check (the row is skipped) or waits for this row's commit (and is held).

        Staff moves keep the record straight: moving INTO held sets held_reason to
        "staff_review" (a ballot that was already held keeps its original reason);
        moving OUT of invalidated clears invalidated_reason and invalidated_by. The audit
        rows keep the history.

        Each row's atomic() must be the OUTERMOST transaction, so its identity locks are
        released at its own commit. Django runs admin actions outside any transaction and
        ATOMIC_REQUESTS is off; switching that on would hold every row's locks until the
        end of the action, taken in pk order rather than key order (two admins could
        deadlock, and voters on those identities would wait for the whole action)."""
        skipped = []
        for picked in queryset.order_by("pk"):
            try:
                with transaction.atomic():
                    lock_identity(picked.voter_phone, picked.voter_email)
                    ballot = Ballot.objects.select_for_update().filter(pk=picked.pk).first()
                    if ballot is None or (ballot.voter_phone, ballot.voter_email) != (
                        picked.voter_phone,
                        picked.voter_email,
                    ):
                        raise _Skip  # erased or deleted while we waited for the lock
                    if (
                        status == Ballot.Status.COUNTED
                        and ballot.status != Ballot.Status.COUNTED
                        and has_counted_twin(
                            phone=ballot.voter_phone,
                            email=ballot.voter_email,
                            exclude_pk=ballot.pk,
                        )
                    ):
                        raise _Skip
                    updates = {"status": status}
                    if status == Ballot.Status.INVALIDATED:
                        updates.update(
                            invalidated_reason=reason or "staff_bulk", invalidated_by=request.user
                        )
                    else:
                        if ballot.status == Ballot.Status.INVALIDATED:
                            updates.update(invalidated_reason="", invalidated_by=None)
                        if status == Ballot.Status.HELD and ballot.status != Ballot.Status.HELD:
                            updates["held_reason"] = reason
                    Ballot.objects.filter(pk=ballot.pk).update(**updates)
                    audit.record(
                        request.user,
                        action,
                        ballot,
                        before={"status": ballot.status},
                        after={"status": status, "reason": reason},
                    )
            except (IntegrityError, _Skip):
                skipped.append(picked.pk)
        if skipped:
            self.message_user(
                request,
                f"{len(skipped)} ballot(s) skipped, nothing changed for them: another ballot "
                f"already holds the same phone or email, or the ballot changed meanwhile. "
                f"Ballot ids: "
                f"{', '.join(str(pk) for pk in skipped)}.",
                messages.WARNING,
            )

    @admin.action(description="Mark selected ballots COUNTED (audit-logged)")
    def mark_counted(self, request, queryset):
        self._bulk(request, queryset, Ballot.Status.COUNTED, "ballot.count")

    @admin.action(description="Mark selected ballots HELD (audit-logged)")
    def mark_held(self, request, queryset):
        self._bulk(request, queryset, Ballot.Status.HELD, "ballot.hold", "staff_review")

    @admin.action(description="INVALIDATE selected ballots (audit-logged)")
    def mark_invalidated(self, request, queryset):
        self._bulk(request, queryset, Ballot.Status.INVALIDATED, "ballot.invalidate", "staff_bulk")
