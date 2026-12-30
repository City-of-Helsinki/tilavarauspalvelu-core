from typing import TYPE_CHECKING

from auditlog.admin import LogEntryAdmin as OriginalLogEntryAdmin
from auditlog.models import LogEntry
from django.contrib import admin
from django.utils.translation import gettext_lazy as _
from rangefilter.filters import DateRangeFilter
from whenever import ZonedDateTime

from tilavarauspalvelu.admin.log_entry.filters import LogEntryResourceTypeFilter
from tilavarauspalvelu.admin.log_entry.paginator import LogEntryPaginator
from utils.date_utils import DEFAULT_TIMEZONE_ID

if TYPE_CHECKING:
    import datetime

    from django.db import models
    from django_stubs_ext import StrOrPromise

    from tilavarauspalvelu.typing import WSGIRequest


admin.site.unregister(LogEntry)


@admin.register(LogEntry)
class LogEntryAdmin(OriginalLogEntryAdmin):
    # Both features query all log entries on every page load. Use the date range filter for dates.
    date_hierarchy = None
    show_full_result_count = False
    paginator = LogEntryPaginator
    list_select_related = ["content_type", "actor"]
    list_display = [
        "created",
        "resource_url",
        "object_id",
        "action",
        "msg_short",
        "user_url",
    ]
    search_fields = [
        "object_repr",
        "actor__first_name",
        "actor__last_name",
        "actor__username",
    ]
    search_help_text = _(
        "Search by object name or actor name. A number finds the log entries of the object with that ID."
    )
    list_filter = [
        ("timestamp", DateRangeFilter),
        "action",
        LogEntryResourceTypeFilter,
    ]
    readonly_fields = [
        "created",
        "resource_url",
        "action",
        "user_url",
        "msg",
        "additional_data",
    ]
    fieldsets = [
        (None, {"fields": ["created", "user_url", "resource_url"]}),
        (_("Changes"), {"fields": ["action", "msg", "additional_data"]}),
    ]

    @admin.display(description=_("Created"), ordering="timestamp")  # Override to add ordering
    def created(self, obj: LogEntry) -> datetime.datetime:
        return super().created(obj)

    @admin.display(description=_("User"), ordering="actor__id")  # Override to add ordering
    def user_url(self, obj: LogEntry) -> str:
        return super().user_url(obj)

    @admin.display(description=_("Resource"), ordering="content_type__model")  # Override to add ordering
    def resource_url(self, obj: LogEntry) -> str:
        return super().resource_url(obj)

    def get_rangefilter_timestamp_title(
        self,
        request: WSGIRequest,
        field_path: str,  # noqa: ARG002
    ) -> StrOrPromise:
        return _("Created at")

    def get_rangefilter_timestamp_default(self, request: WSGIRequest) -> tuple[datetime.datetime, None]:
        """Return the first and the last date that the filter shows when the user has not selected dates."""
        now = ZonedDateTime.now(DEFAULT_TIMEZONE_ID)
        three_months_ago = now.subtract(months=3, disambiguation="compatible")
        return three_months_ago.to_stdlib(), None

    def get_queryset(self, request: WSGIRequest) -> models.QuerySet[LogEntry]:
        self.request = request
        now = ZonedDateTime.now(DEFAULT_TIMEZONE_ID)
        cutoff = now.subtract(years=2, disambiguation="compatible")  # Don't show records older than 2 years
        return super().get_queryset(request=request).filter(timestamp__gte=cutoff.to_stdlib())

    def get_search_results(
        self,
        request: WSGIRequest,
        queryset: models.QuerySet[LogEntry],
        search_term: str,
    ) -> tuple[models.QuerySet[LogEntry], bool]:
        # Search ids with the index on 'object_id'. The text search casts ids to text, which reads every row.
        search_term = search_term.strip()
        if search_term.isdecimal():
            object_id = int(search_term)
            return queryset.filter(object_id=object_id), False

        return super().get_search_results(request, queryset, search_term)
