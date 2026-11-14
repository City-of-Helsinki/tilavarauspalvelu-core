import copy
from typing import TYPE_CHECKING, Any

from admin_extra_buttons.decorators import button
from admin_extra_buttons.mixins import ExtraButtonsMixin
from django import forms
from django.contrib import admin, messages
from django.db.models import OuterRef
from django.urls import reverse
from django.utils.html import format_html
from django.utils.text import format_lazy
from django.utils.translation import gettext_lazy as _

from tilavarauspalvelu.admin.reservable_time_span.admin import ReservableTimeSpanInline
from tilavarauspalvelu.constants import NEVER_ANY_OPENING_HOURS_HASH
from tilavarauspalvelu.exceptions import MissingValueError
from tilavarauspalvelu.integrations.opening_hours.hauki_resource_hash_updater import HaukiResourceHashUpdater
from tilavarauspalvelu.integrations.sentry import SentryLogger
from tilavarauspalvelu.models import OriginHaukiResource, ReservableTimeSpan, ReservationUnit
from utils.db import SubqueryCount
from utils.external_service.errors import ExternalServiceError

if TYPE_CHECKING:
    from django.db.models import QuerySet
    from django.http import HttpRequest


__all__ = [
    "OriginHaukiResourceAdmin",
]


class ReservationUnitInline(admin.TabularInline):
    model = ReservationUnit
    fields = ("id", "reservation_unit_link")
    readonly_fields = fields
    can_delete = False
    extra = 0

    def has_add_permission(self, request: HttpRequest, obj: OriginHaukiResource | None = None) -> bool:
        return False

    def reservation_unit_link(self, obj: ReservationUnit) -> str:
        url = reverse("admin:tilavarauspalvelu_reservationunit_change", args=(obj.pk,))

        return format_html(f"<a href={url}>{obj.name_fi}</a>")


class OriginHaukiResourceAdminForm(forms.ModelForm):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        if self.instance.opening_hours_hash == NEVER_ANY_OPENING_HOURS_HASH:
            help_texts = self._meta.help_texts
            if help_texts is None:
                msg = "OriginHaukiResourceAdminForm.Meta has no help texts"
                raise MissingValueError(msg)

            # The admin reads the help texts of read-only fields from the form options, which all forms share.
            # Give this form its own options, so that the note is not added to the shared help texts.
            self._meta = copy.copy(self._meta)
            self._meta.help_texts = {
                **help_texts,
                # The Django stubs allow only 'str' help texts, but Django also accepts lazy strings.
                "opening_hours_hash": format_lazy(  # type: ignore[dict-item]
                    "{} {}",
                    help_texts["opening_hours_hash"],
                    _("OriginHaukiResources with this specific hash never have any opening hours."),
                ),
            }

    class Meta:
        model = OriginHaukiResource
        fields: list[str] = []  # Use fields from ModelAdmin
        help_texts = {
            "id": _("ID of the resource in Hauki."),
            "opening_hours_hash": _("Hash of the opening hours. Used to determine if the opening hours have changed."),
            "latest_fetched_date": _(
                "All opening hours have been fetched from Hauki up until this date. "
                "Opening hours are fetched until the last day of the month two years from now."
            ),
        }


@admin.register(OriginHaukiResource)
class OriginHaukiResourceAdmin(ExtraButtonsMixin, admin.ModelAdmin):
    # Functions
    actions = ["update_reservable_time_spans_action"]

    # List
    list_display = [
        "id",
        "linked_reservation_units",
        "reservable_time_spans_count",
        "latest_fetched_date",
    ]
    ordering = ["id"]

    # Form
    form = OriginHaukiResourceAdminForm
    inlines = [
        ReservationUnitInline,
        ReservableTimeSpanInline,
    ]
    readonly_fields = [
        "opening_hours_hash",
        "latest_fetched_date",
    ]

    def get_queryset(self, request: HttpRequest) -> QuerySet:
        return (
            super()
            .get_queryset(request)
            .annotate(
                # Count only the time spans of the resources on the page.
                reservable_time_spans_count=SubqueryCount(
                    ReservableTimeSpan.objects.filter(resource=OuterRef("pk")).values("id"),
                ),
            )
            .prefetch_related("reservation_units")
        )

    def get_readonly_fields(self, request: HttpRequest, obj: OriginHaukiResource | None = None) -> list[str]:
        if obj:
            return ["id", *self.readonly_fields]
        return self.readonly_fields

    def reservable_time_spans_count(self, obj: OriginHaukiResource) -> int:
        return getattr(obj, "reservable_time_spans_count", -1)

    def linked_reservation_units(self, obj: OriginHaukiResource) -> str:
        reservation_unit_names = (
            reservation_unit.name_fi or reservation_unit.name_en or reservation_unit.name_sv
            for reservation_unit in obj.reservation_units.all()
        )
        return ", ".join(name for name in reservation_unit_names if name)

    @button(label=_("Update all reservable time spans"), change_list=True)
    def update_all_hauki_resources_reservable_time_spans(
        self,
        request: "HttpRequest",  # noqa: UP037
    ) -> None:
        try:
            HaukiResourceHashUpdater().run(force_refetch=True)
        except ExternalServiceError as error:
            SentryLogger.log_exception(error, details="Hauki resources: all")
            message = _("Could not update the reservable time spans from Hauki.")
            self.message_user(request, message, level=messages.ERROR)
            return

        self.message_user(request, _("Reservable Time Spans updated."))

    @button(label=_("Update reservable time spans"), change_form=True)
    def update_single_hauki_resource_reservable_times_pans(
        self,
        request: "HttpRequest",  # noqa: UP037
        pk: str,
    ) -> None:
        try:
            hauki_resource_id = int(pk)
            HaukiResourceHashUpdater([hauki_resource_id]).run(force_refetch=True)
        except (ValueError, ExternalServiceError) as error:
            SentryLogger.log_exception(error, details=f"Hauki resources: {pk}")
            message = _("Could not update the reservable time spans from Hauki.")
            self.message_user(request, message, level=messages.ERROR)
            return

        self.message_user(request, _("Reservable Time Spans updated."))

    def update_reservable_time_spans_action(
        self,
        request: HttpRequest,
        queryset: QuerySet[OriginHaukiResource],
    ) -> None:
        ids: list[int] = list(queryset.values_list("id", flat=True))
        try:
            HaukiResourceHashUpdater(ids).run(force_refetch=True)
        except ExternalServiceError as error:
            SentryLogger.log_exception(error, details=f"Hauki resources: {ids}")
            message = _("Could not update the reservable time spans from Hauki.")
            self.message_user(request, message, level=messages.ERROR)
            return

        self.message_user(request, _("Reservable Time Spans updated."))
