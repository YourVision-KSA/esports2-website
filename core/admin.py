"""Core admin. SiteConfig changes and every PII export are audit-logged."""

import csv
import re

from django import forms
from django.contrib import admin
from django.forms.models import model_to_dict
from django.http import HttpResponse

from . import audit, privacy
from .models import AuditLog, Game, OutboxEmail, SiteConfig, TierStat

# Spreadsheet apps evaluate a cell that starts with one of these as a formula
# (CSV/formula injection — audit 2026-11-13). Registrants control names and gamer tags.
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
# ...except an international phone number (+9665XXXXXXXX): "+" then digits only is a
# plain number to a spreadsheet, and a quote in front would break the exported phones.
_PLAIN_PHONE = re.compile(r"^\+\d+$")


def csv_safe(value) -> str:
    """Neutralise a cell for Excel/Sheets: a leading quote makes it plain text."""
    text = "" if value is None else str(value)
    if _PLAIN_PHONE.match(text):
        return text
    return "'" + text if text.startswith(_FORMULA_PREFIXES) else text


def export_csv_action(fields, description="Export selected to CSV (audit-logged)"):
    """Factory for admin CSV export actions. Superuser-only; every export is
    audit-logged (docs/data-model.md). Use for anything containing PII."""

    def export(modeladmin, request, queryset):
        if not request.user.is_superuser:
            modeladmin.message_user(request, "Exports are admin-only.", level=30)
            return None
        audit.record(
            request.user,
            "export.csv",
            model=modeladmin.model._meta.label,
            object_id=f"count={queryset.count()}",
        )
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = "attachment; filename=export.csv"
        writer = csv.writer(response)
        writer.writerow(fields)
        for obj in queryset:
            writer.writerow([csv_safe(getattr(obj, f, "")) for f in fields])
        return response

    export.short_description = description
    export.__name__ = "export_csv"
    return export


class SupervisorSafeMixin:
    """Makes an admin safe to hand to the read-only supervisor role (docs/product.md §2).

    A non-superuser who can open the admin sees only what `supervisor_fields` lists:
    names, gamer tags, organisation, game, status, timestamps — never a phone, an email,
    a token or link, a network hash or free-text audit detail. Everything is an ALLOW
    list, so a field added to a model later stays hidden until someone lists it here.

    What it closes (found 2026-12-15, each with a failing test first):
      * custom admin actions run for ANY user who can open the list, view-only included
        (Django does not check the change permission for them) → no actions at all for
        a non-superuser;
      * every local model field is accepted as a changelist filter straight from the URL
        (?phone__startswith=+9665...), a one-prefix-at-a-time oracle for a phone, an
        email or a token → a lookup on a hidden field is refused (400);
      * hidden fields in list columns, search, list filters, and on the detail page.
    Superusers see and do everything, exactly as before. `supervisor_fields` must name
    model fields only (list_display items such as methods are hidden from non-superusers).
    """

    supervisor_fields: tuple = ()
    supervisor_search_fields: tuple = ()

    def _restricted(self, request) -> bool:
        return not request.user.is_superuser

    def get_actions(self, request):
        return super().get_actions(request) if not self._restricted(request) else {}

    def get_list_display(self, request):
        columns = super().get_list_display(request)
        if not self._restricted(request):
            return columns
        return [c for c in columns if c in self.supervisor_fields] or ["__str__"]

    def get_list_filter(self, request):
        filters = super().get_list_filter(request)
        if not self._restricted(request):
            return filters
        return [
            f for f in filters if isinstance(f, str) and f.split("__")[0] in self.supervisor_fields
        ]

    def get_search_fields(self, request):
        if not self._restricted(request):
            return super().get_search_fields(request)
        return self.supervisor_search_fields

    def get_fields(self, request, obj=None):
        fields = super().get_fields(request, obj)
        if not self._restricted(request):
            return fields
        return [f for f in fields if f in self.supervisor_fields]

    def get_readonly_fields(self, request, obj=None):
        fields = super().get_readonly_fields(request, obj)
        if not self._restricted(request):
            return fields
        return [f for f in fields if f in self.supervisor_fields]

    def lookup_allowed(self, lookup, value, request=None):
        if request is not None and self._restricted(request):
            if lookup.split("__")[0] not in {*self.supervisor_fields, "pk"}:
                return False
        return super().lookup_allowed(lookup, value, request)


class SuperuserOnlyMixin:
    """Closes an admin to everyone but superusers, whatever permissions a group holds
    (security review 2026-12-15, L4). For the two admins no role should ever open: queued
    emails carry manage and badge links, and SiteConfig opens and closes the event's
    phases. Without this, one mistaken view_* grant in the Groups page exposes them."""

    def _allowed(self, request) -> bool:
        return request.user.is_active and request.user.is_superuser

    def has_module_permission(self, request):
        return self._allowed(request)

    def has_view_permission(self, request, obj=None):
        return self._allowed(request)

    def has_change_permission(self, request, obj=None):
        return self._allowed(request) and super().has_change_permission(request, obj)

    def has_add_permission(self, request):
        return self._allowed(request) and super().has_add_permission(request)

    def has_delete_permission(self, request, obj=None):
        return self._allowed(request) and super().has_delete_permission(request, obj)


@admin.register(Game)
class GameAdmin(admin.ModelAdmin):
    list_display = ("slug", "name_ar", "status", "seats", "waitlist_cap", "display_order")
    list_editable = ("status", "display_order")
    prepopulated_fields = {"slug": ("name_en",)}


class SiteConfigForm(forms.ModelForm):
    class Meta:
        model = SiteConfig
        fields = [
            "vote_opens_at",
            "vote_closes_at",
            "registration_opens_at",
            "registration_closes_at",
            "event_start_date",
            "event_end_date",
            "archived",
            "stream_url_1",
            "stream_url_2",
            "stream_url_3",
        ]

    def clean_registration_opens_at(self):
        """Refuse to schedule registration while the privacy notice is unfinished
        (core/privacy.py — audit 2026-11-13). The registration views enforce the same
        rule at request time, so this is the early, visible warning for staff.

        Only when the date is being set or changed: with a date already saved, staff
        must still be able to edit the other fields (stream URLs, event dates, archive)."""
        value = self.cleaned_data.get("registration_opens_at")

        def to_second(moment):  # the admin's time box has no microseconds
            return moment.replace(microsecond=0) if moment else None

        unchanged = to_second(value) == to_second(self.instance.registration_opens_at)
        if value and not unchanged and not privacy.notice_complete():
            missing = ", ".join(sorted({key for key, _ in privacy.unfilled_placeholders()}))
            raise forms.ValidationError(f"{privacy.STAFF_MESSAGE} Unfilled: {missing}.")
        return value


@admin.register(SiteConfig)
class SiteConfigAdmin(SuperuserOnlyMixin, admin.ModelAdmin):
    """The phase switch. Every change is audit-logged; only one row ever exists."""

    form = SiteConfigForm

    def has_add_permission(self, request):
        return not SiteConfig.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        before = model_to_dict(SiteConfig.get_solo()) if change else None
        super().save_model(request, obj, form, change)
        audit.record(
            request.user,
            "siteconfig.change",
            obj,
            before={k: str(v) for k, v in (before or {}).items()},
            after={k: str(v) for k, v in model_to_dict(obj).items()},
        )


@admin.register(AuditLog)
class AuditLogAdmin(SupervisorSafeMixin, admin.ModelAdmin):
    """Read-only: the audit trail is append-only by design. A supervisor sees who did
    what, to which object and when — not before/after, which hold free-text reasons that
    staff typed (a phone number may be in one) and the bracket draw seed."""

    list_display = ("created_at", "actor", "action", "model", "object_id")
    list_filter = ("action", "model")
    search_fields = ("object_id",)
    supervisor_fields = ("id", "created_at", "actor", "action", "model", "object_id")
    supervisor_search_fields = ("object_id",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(OutboxEmail)
class OutboxEmailAdmin(SuperuserOnlyMixin, admin.ModelAdmin):
    """Read-only. Bodies can hold a manage link (a credential) until sent; sent bodies
    are blanked by core/outbox.py (audit 2026-11-13). Retrying a failed email = set it
    back to queued with the action below."""

    list_display = ("to_email", "subject", "status", "attempts", "next_attempt_at", "created_at")
    list_filter = ("status",)
    readonly_fields = (
        "to_email",
        "subject",
        "body_text",
        "status",
        "attempts",
        "next_attempt_at",
        "last_error",
        "created_at",
        "updated_at",
    )
    actions = ["retry"]

    def has_add_permission(self, request):
        return False

    @admin.action(description="Retry selected failed emails")
    def retry(self, request, queryset):
        n = queryset.filter(status=OutboxEmail.Status.FAILED).update(
            status=OutboxEmail.Status.QUEUED, attempts=0, next_attempt_at=None
        )
        self.message_user(request, f"{n} email(s) queued again.")


@admin.register(TierStat)
class TierStatAdmin(admin.ModelAdmin):
    """Read-only view of the 3D tier counters (no PII). Trend: manage.py tier_report."""

    list_display = ("day", "device", "outcome", "count")
    list_filter = ("device", "outcome", "day")
    date_hierarchy = "day"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
