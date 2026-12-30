import dataclasses
import datetime
import itertools
from typing import TYPE_CHECKING, Any, overload

from django.conf import settings
from django.db import models
from lookup_property import L
from whenever import Instant, TimeDelta

from tilavarauspalvelu.enums import AccessType, ApplicationRoundStatusChoice, ReservationStartInterval
from tilavarauspalvelu.exceptions import HaukiAPIError, MissingValueError
from tilavarauspalvelu.integrations.opening_hours.hauki_api_client import HaukiAPIClient
from tilavarauspalvelu.integrations.opening_hours.hauki_api_types import HaukiTranslatedField
from tilavarauspalvelu.integrations.sentry import SentryLogger
from tilavarauspalvelu.integrations.verkkokauppa.product.exceptions import CreateOrUpdateAccountingError
from tilavarauspalvelu.integrations.verkkokauppa.product.types import (
    CreateOrUpdateAccountingParams,
    CreateProductParams,
    ProductInvoicingParams,
)
from tilavarauspalvelu.integrations.verkkokauppa.verkkokauppa_api_client import VerkkokauppaAPIClient
from tilavarauspalvelu.models import OriginHaukiResource, PaymentProduct, PriceComponent, Reservation, TaxLevelRate
from tilavarauspalvelu.tasks import (
    create_statistics_for_reservations_task,
    notify_reservation_on_access_type_change_task,
)
from utils.date_utils import (
    DEFAULT_TIMEZONE,
    DEFAULT_TIMEZONE_ID,
    datetime_difference,
    local_date,
    local_date_of,
    local_datetime,
    local_next_start_of_day,
    local_start_of_day,
)

if TYPE_CHECKING:
    from collections.abc import Collection

    from tilavarauspalvelu.integrations.opening_hours.hauki_api_types import HaukiAPIResource
    from tilavarauspalvelu.models import PaymentAccounting, PaymentMerchant, ReservationUnit, ReservationUnitAccessType
    from tilavarauspalvelu.typing import TimeSpan


__all__ = [
    "ReservationUnitActions",
]


class ReservationUnitHaukiExporter:
    """
    Contains methods for sending ReservationUnit data to Hauki API.

    Kept separate from ReservationUnitActions to keep the class smaller and easier to read.
    """

    reservation_unit: ReservationUnit

    def send_reservation_unit_to_hauki(self) -> None:
        # Initialise data for the Hauki API
        hauki_resource_data = self._convert_reservation_unit_to_hauki_resource_data()

        # Send the data to Hauki API
        if self.reservation_unit.origin_hauki_resource is None:
            self._create_hauki_resource(hauki_resource_data)
        else:
            self._update_hauki_resource(hauki_resource_data)

    def _convert_reservation_unit_to_hauki_resource_data(self) -> dict[str, Any]:
        parent_unit_resource_id = self._get_parent_resource_id()
        if not parent_unit_resource_id:
            msg = "Parent Unit does not have 'Hauki Resource' set and could not get it from Hauki API."
            raise HaukiAPIError(msg)

        if not self.reservation_unit.unit.tprek_department_id:
            msg = "Parent Unit does not have a department id."
            raise HaukiAPIError(msg)

        return {
            "name": HaukiTranslatedField(
                fi=self.reservation_unit.name_fi,
                sv=self.reservation_unit.name_sv,
                en=self.reservation_unit.name_en,
            ),
            "description": HaukiTranslatedField(
                fi=self.reservation_unit.description,
                sv=self.reservation_unit.description,
                en=self.reservation_unit.description,
            ),
            "resource_type": "reservable",
            "origins": [
                {
                    "data_source": {
                        "id": "tvp",
                        "name": "Tilavarauspalvelu",
                    },
                    "origin_id": str(self.reservation_unit.ext_uuid),
                }
            ],
            "parents": [parent_unit_resource_id],
            "organization": f"tprek:{self.reservation_unit.unit.tprek_department_id}",
            "address": None,
            "children": [],
            "extra_data": {},
            "is_public": True,
            "timezone": "Europe/Helsinki",
        }

    def _get_parent_resource_id(self) -> int | None:
        """Get the parent units hauki resource id, so that the reservation unit can be added as a child in Hauki API."""
        parent_unit = self.reservation_unit.unit

        # If the parent has an origin_hauki_resource_id, use that
        if parent_unit.origin_hauki_resource is not None:
            return parent_unit.origin_hauki_resource.id

        # Unit doesn't have a hauki resource set, so try to get it from Hauki API
        # If the unit doesn't have a tprek_id, we can't get it from hauki
        if parent_unit.tprek_id is None:
            return None

        unit_origin_resource_id = f"tprek:{parent_unit.tprek_id}"
        try:
            resource_data = HaukiAPIClient.get_resource(hauki_resource_id=unit_origin_resource_id)
            return resource_data["id"]
        except KeyError, IndexError, TypeError:
            return None

    def _create_hauki_resource(self, hauki_resource_data: dict[str, Any]) -> None:
        """Create a new HaukiResource in Hauki API for the ReservationUnit."""
        # New Hauki Resource, create it in Hauki API and update the reservation unit
        response_data: HaukiAPIResource = HaukiAPIClient.create_resource(data=hauki_resource_data)

        # Save the returned Hauki Resource to the database as OriginHaukiResource
        origin_hauki_resource, _ = OriginHaukiResource.objects.get_or_create(id=response_data["id"])

        self.reservation_unit.origin_hauki_resource = origin_hauki_resource
        self.reservation_unit.save()

    def _update_hauki_resource(self, hauki_resource_data: dict[str, Any]) -> None:
        """Update the Hauki Resource in Hauki API with ReservationUnits data."""
        origin_hauki_resource = self.reservation_unit.origin_hauki_resource
        if origin_hauki_resource is None:
            msg = "The caller updates only a reservation unit that has a Hauki resource."
            raise MissingValueError(msg)
        hauki_resource_data["id"] = origin_hauki_resource.id

        # Existing Hauki Resource, update it in Hauki API
        HaukiAPIClient.update_resource(data=hauki_resource_data)


@dataclasses.dataclass(slots=True, frozen=True)
class ReservationUnitActions(ReservationUnitHaukiExporter):
    reservation_unit: ReservationUnit

    def get_actual_before_buffer(
        self,
        reservation_begin: datetime.datetime,
        override: datetime.timedelta | None = None,
    ) -> datetime.timedelta:
        """
        Helper for finding actual buffer time before for a reservation unit to be used for its reservation.

        For reservation units where only one reservation is possible per day,
        the buffer is dependent on the reservation begin time (last until beginning of day).

        In some cases, an override can be provided that will be used instead of the reservation unit's value,
        but the override can not be used for reservation units that block the whole day.
        """
        if self.reservation_unit.reservation_block_whole_day:
            start_of_day = local_start_of_day(reservation_begin)
            return datetime_difference(start_datetime=start_of_day, end_datetime=reservation_begin)

        if override is not None:
            return override
        return self.reservation_unit.buffer_time_before

    def get_actual_after_buffer(
        self,
        reservation_end: datetime.datetime,
        override: datetime.timedelta | None = None,
    ) -> datetime.timedelta:
        """
        Helper for finding actual buffer time after for a reservation unit to be used for its reservation.

        For reservation units where only one reservation is possible per day,
        the buffer is dependent on the reservation end time (last until end of day).
        For reservations ending at midnight the next day, the buffer should be 0.

        In some cases, an override can be provided that will be used instead of the reservation unit's value,
        but the override can not be used for reservation units that block the whole day.
        """
        if self.reservation_unit.reservation_block_whole_day:
            start_of_day = local_start_of_day(reservation_end)
            local_reservation_end = reservation_end.astimezone(DEFAULT_TIMEZONE)
            if local_reservation_end == start_of_day:
                return datetime.timedelta()

            next_date = local_date_of(start_of_day) + datetime.timedelta(days=1)
            start_of_next_day = local_start_of_day(next_date)
            return datetime_difference(start_datetime=reservation_end, end_datetime=start_of_next_day)

        if override is not None:
            return override
        return self.reservation_unit.buffer_time_after

    def has_overlapping_reservations(
        self,
        *,
        start_datetime: datetime.datetime,
        end_datetime: datetime.datetime,
        buffer_time_before: datetime.timedelta | None = None,
        buffer_time_after: datetime.timedelta | None = None,
        ignore_ids: Collection[int] = (),
    ) -> bool:
        from tilavarauspalvelu.models import Reservation

        qs = Reservation.objects.all().overlapping_reservations(
            reservation_unit=self.reservation_unit,
            begin=start_datetime,
            end=end_datetime,
            buffer_time_before=buffer_time_before,
            buffer_time_after=buffer_time_after,
        )

        if ignore_ids:
            qs = qs.exclude(pk__in=ignore_ids)

        return qs.exists()

    @property
    def reservation_units_with_common_hierarchy(self) -> models.QuerySet:
        """
        Find all "related" ReservationUnits where any one of these is true:
        1) There are common resources
        2) There are spaces belonging to the same "family"/hierarchy
           (see. `tilavarauspalvelu.models.reservation_unit_hierarchy.model.ReservationUnitHierarchy`)

        This method is used for finding all ReservationUnits that influence the availability of this ReservationUnit.

        Before making a new reservation, we need to ensure there are no overlapping reservations on any
        "related" ReservationUnits. For a new reservation to be allowed on a ReservationUnit, all its spaces and
        resources must be available during the reservation's time. If any "related" ReservationUnits already have
        reservations overlapping with the new one, the new reservation can not be made.
        """
        from tilavarauspalvelu.models import ReservationUnit

        return ReservationUnit.objects.filter(pk=self.reservation_unit.pk).reservation_units_with_common_hierarchy()

    def get_possible_start_times(self, on_date: datetime.date) -> set[datetime.time]:
        if self.reservation_unit.origin_hauki_resource is None:
            return set()

        time_spans: list[TimeSpan] = list(
            self.reservation_unit.origin_hauki_resource.reservable_time_spans
            .filter(
                start_datetime__date__lte=on_date,
                end_datetime__date__gte=on_date,
            )
            .order_by("start_datetime")
            .values("start_datetime", "end_datetime")
        )

        min_duration = TimeDelta(self.reservation_unit.min_reservation_duration or datetime.timedelta())
        start_interval = TimeDelta(minutes=self.reservation_unit.actions.start_interval_minutes)

        # A reservation can end at midnight at the end of the day.
        start_of_day = Instant(local_start_of_day(on_date))
        end_of_day = Instant(local_next_start_of_day(on_date))

        possible_start_times: set[datetime.time] = set()

        for time_span in time_spans:
            span_start = max(Instant(time_span["start_datetime"]), start_of_day)
            span_end = min(Instant(time_span["end_datetime"]), end_of_day)

            # The start times follow the wall clock, so a daylight saving time change does not move them.
            start_wall_clock = span_start.to_tz(DEFAULT_TIMEZONE_ID).to_plain()

            while True:
                start = start_wall_clock.assume_tz(DEFAULT_TIMEZONE_ID, disambiguation="compatible")

                # "compatible" uses the first repeated autumn hour. It is too early if the span starts in the second.
                if start.to_instant() < span_start:
                    start = start_wall_clock.assume_tz(DEFAULT_TIMEZONE_ID, disambiguation="later")

                # The spring daylight saving time change skips an hour of the wall clock.
                # A skipped time moves forward by one hour, so only a time that exists can show that the span has ended.
                start_exists = start.to_plain() == start_wall_clock
                if start_exists and start >= span_end:
                    break

                time_left = span_end - start.to_instant()

                # Don't include times at the end timespans that are too small
                if start_exists and time_left >= min_duration:
                    possible_start_times.add(start_wall_clock.time().to_stdlib())

                start_wall_clock = start_wall_clock.add(start_interval, naive_arithmetic_ok=True)

        return possible_start_times

    def get_possible_start_times_staff(self) -> set[datetime.time]:
        # Staff reservations ignore start intervals longer than 30 minutes
        interval_minutes = min(self.reservation_unit.actions.start_interval_minutes, 30)

        return {
            datetime.time(hour=hour, minute=minute) for hour in range(24) for minute in range(0, 60, interval_minutes)
        }

    def is_open(self, *, start_datetime: Instant, end_datetime: Instant) -> bool:
        origin_hauki_resource = self.reservation_unit.origin_hauki_resource
        if not origin_hauki_resource:
            return False

        return origin_hauki_resource.actions.is_reservable(
            start_datetime=start_datetime.to_stdlib(),
            end_datetime=end_datetime.to_stdlib(),
        )

    def is_in_open_application_round(self, *, start_date: datetime.date, end_date: datetime.date) -> bool:
        from tilavarauspalvelu.models import ApplicationRound

        return (
            ApplicationRound.objects
            .filter(
                reservation_units=self.reservation_unit,
                reservation_period_end_date__gte=start_date,
                reservation_period_begin_date__lte=end_date,
            )
            .exclude(
                L(status=ApplicationRoundStatusChoice.RESULTS_SENT),
            )
            .exists()
        )

    def is_valid_staff_start_interval(self, begin_time: datetime.time) -> bool:
        interval_minutes = self.reservation_unit.actions.start_interval_minutes

        # Staff reservations ignore start intervals longer than 30 minutes
        interval_minutes = min(interval_minutes, 30)

        # For staff reservations, we don't need to care about opening hours,
        # so we can just check start interval from the beginning of the day.
        return begin_time.second == 0 and begin_time.microsecond == 0 and begin_time.minute % interval_minutes == 0

    def get_merchant(self) -> PaymentMerchant | None:
        if self.reservation_unit.payment_merchant is not None:
            return self.reservation_unit.payment_merchant
        if self.reservation_unit.unit and self.reservation_unit.unit.payment_merchant is not None:
            return self.reservation_unit.unit.payment_merchant

        return None

    def get_accounting(self) -> PaymentAccounting | None:
        if self.reservation_unit.payment_accounting is not None:
            return self.reservation_unit.payment_accounting
        if self.reservation_unit.unit:
            return self.reservation_unit.unit.payment_accounting
        return None

    @overload
    def get_access_type_at(self, moment: datetime.datetime, *, default: AccessType) -> AccessType: ...

    @overload
    def get_access_type_at(self, moment: datetime.datetime, *, default: None = None) -> AccessType | None: ...

    def get_access_type_at(self, moment: datetime.datetime, *, default: AccessType | None = None) -> AccessType | None:
        on_date = local_date_of(moment)
        qs = self.reservation_unit.access_types.active(on_date=on_date)
        return qs.values_list("access_type", flat=True).first() or default

    def get_access_types_on_period(
        self,
        *,
        begin_date: datetime.date,
        end_date: datetime.date,
    ) -> dict[datetime.date, AccessType]:
        """
        Get a dict that maps all dates on the given period to the access type that is active on that date.
        A value from the period might be missing if no access type is active on that date.
        An empty dict is returned if there are no access types found from the given period.
        """
        access_types_by_date: dict[datetime.date, AccessType] = {}

        access_types: list[ReservationUnitAccessType] = list(
            self.reservation_unit.access_types
            .all()
            .on_period(begin_date=begin_date, end_date=end_date)
            .order_by("begin_date")
        )
        if not access_types:
            return access_types_by_date

        # Note: 'itertools.pairwise' will be empty if there is only one access type
        for current_one, next_one in itertools.pairwise(access_types):
            date = max(current_one.begin_date, begin_date)
            access_type = AccessType(current_one.access_type)

            while date < next_one.begin_date:
                access_types_by_date[date] = access_type
                date += datetime.timedelta(days=1)

        # Handle last/only access type separately.
        # If there is only one access type, this is needed since 'pairwise' will return an empty iterator.
        # For last access type, this is needed to fill dict until 'end_date' since 'end_date' can be
        # after the last access type's 'begin_date'
        access_type = AccessType(access_types[-1].access_type)
        date = access_types[-1].begin_date

        while date <= end_date:
            access_types_by_date[date] = access_type
            date += datetime.timedelta(days=1)

        return access_types_by_date

    @property
    def start_interval_minutes(self) -> int:
        return ReservationStartInterval(self.reservation_unit.reservation_start_interval).as_number

    def is_reservable_at(self, moment: Instant) -> bool:
        begins_at = self.reservation_unit.reservation_begins_at
        ends_at = self.reservation_unit.reservation_ends_at

        reservation_begins = Instant.MIN if begins_at is None else Instant(begins_at)
        reservation_ends = Instant.MAX if ends_at is None else Instant(ends_at)

        if reservation_begins == reservation_ends:
            return False

        if reservation_begins < reservation_ends:
            return reservation_begins <= moment < reservation_ends

        return moment < reservation_ends or reservation_begins <= moment

    def update_access_types_for_reservations(self) -> None:
        """
        Update access types for future reservations in the reservation unit
        based on currently defined access types.
        """
        now = local_datetime()

        access_types = list(
            self.reservation_unit.access_types.filter(L(end_date__gt=local_date_of(now))).order_by("-begin_date")
        )
        # If there are no access types, we don't know that to update the reservation to
        if not access_types:
            return

        # Build a list or 'when' expressions that set the access type from its begin date starting from
        # the one most in the future and moving backwards until the current active one is reached.
        # This way reservations will get the correct access type given the currently defined ones.
        whens: list[models.When] = [
            models.When(
                models.Q(begins_at__date__gte=access_type.begin_date),
                then=models.Value(access_type.access_type),
            )
            for access_type in access_types
        ]

        # Update all future or ongoing reservations in the reservation unit to their current access types
        qs = (
            Reservation.objects
            .filter(reservation_unit=self.reservation_unit, ends_at__gt=now)
            .annotate(
                new_access_type=models.Case(
                    *whens,
                    # Use the active access type as the default (even though we should never reach this)
                    default=models.Value(access_types[-1].access_type),
                    output_field=models.CharField(),
                ),
            )
            # Only update reservations that have changed their access type
            .exclude(access_type=models.F("new_access_type"))
        )

        updated_reservations = list(qs.order_by("pk").values_list("pk", flat=True))

        qs.update(access_type=models.F("new_access_type"))

        if settings.SAVE_RESERVATION_STATISTICS:
            create_statistics_for_reservations_task.delay_on_commit(reservation_pks=updated_reservations)

        # Send emails to reservations that have changed their access type
        notify_reservation_on_access_type_change_task.delay_on_commit(reservation_pks=updated_reservations)

    def create_missing_payment_products(self) -> None:
        """Make a verkkokauppa product for each sales item that the reservation unit sells now or later."""
        if self.reservation_unit.is_draft or self.reservation_unit.is_archived:
            return

        merchant = self.get_merchant()
        if merchant is None:
            return

        self._create_payment_products_for_missing_sales_items(merchant=merchant)

    def send_payment_product_accounting(self) -> None:
        """Send the accounting of each product of the current merchant to verkkokauppa."""
        merchant = self.get_merchant()
        if merchant is None:
            return

        accounting = self.get_accounting()
        if accounting is None:
            return

        today = local_date()

        rates_today = TaxLevelRate.objects.effective_on(on_date=today)
        products = (
            self.reservation_unit.payment_products
            .filter(merchant=merchant, sales_item__isnull=False)
            .select_related("sales_item__tax_level")
            .prefetch_related(
                models.Prefetch("sales_item__tax_level__rates", queryset=rates_today, to_attr="rates_today")
            )
            .order_by("pk")
        )

        for product in products:
            # The query leaves out products without a sales item.
            sales_item = product.sales_item
            if sales_item is None:
                msg = "A payment product with accounting has a sales item."
                raise MissingValueError(msg)

            rate = next(iter(sales_item.tax_level.rates_today), None)
            vat_code = rate.vat_code if rate is not None else ""
            if not vat_code:
                SentryLogger.log_message(
                    "Payment product accounting not sent, because the tax rate of its sales item has no VAT code",
                    details={
                        "reservation_unit_id": self.reservation_unit.pk,
                        "payment_product_id": str(product.pk),
                        "sales_item_id": sales_item.pk,
                        "tax_level_id": sales_item.tax_level_id,
                    },
                    level="error",
                )
                continue

            # The request leaves out the product invoicing if any of its fields is empty,
            # such as the material of a sales item that is not invoiced.
            params = CreateOrUpdateAccountingParams(
                vat_code=vat_code,
                internal_order=accounting.internal_order,
                project=accounting.project,
                operation_area=accounting.operation_area,
                company_code=accounting.company_code,
                main_ledger_account=sales_item.main_ledger_account,
                balance_profit_center=accounting.balance_profit_center,
                product_invoicing=ProductInvoicingParams(
                    sales_org=accounting.product_invoicing_sales_org,
                    sales_office=accounting.product_invoicing_sales_office,
                    material=sales_item.material,
                    order_type=accounting.product_invoicing_order_type,
                ),
            )

            try:
                VerkkokauppaAPIClient.create_or_update_accounting(product_uuid=product.pk, params=params)
            except CreateOrUpdateAccountingError as error:
                SentryLogger.log_exception(
                    error,
                    details="Unable to refresh payment product accounting data",
                    reservation_unit_id=self.reservation_unit.pk,
                    payment_product_id=str(product.pk),
                )

    def _create_payment_products_for_missing_sales_items(self, *, merchant: PaymentMerchant) -> None:
        today = local_date()
        rows = list(self.reservation_unit.reservation_unit_pricing_groups.order_by("begins"))
        past_or_active_rows = [row for row in rows if row.begins <= today]
        current_rows = past_or_active_rows[-1:] + [row for row in rows if row.begins > today]
        pricing_group_pks = {row.pricing_group_id for row in current_rows}

        components = PriceComponent.objects.filter(
            models.Q(valid_until__isnull=True) | models.Q(valid_until__gt=today),
            pricing_group__in=pricing_group_pks,
            sales_item__isnull=False,
        )
        sales_item_pks = set(components.values_list("sales_item_id", flat=True))

        existing_products = self.reservation_unit.payment_products.filter(merchant=merchant)
        sales_item_pks_with_product = set(existing_products.values_list("sales_item_id", flat=True))

        for sales_item_pk in sorted(sales_item_pks - sales_item_pks_with_product):
            params = CreateProductParams(
                namespace=settings.VERKKOKAUPPA_NAMESPACE,
                namespace_entity_id=f"{self.reservation_unit.pk}:{sales_item_pk}",
                merchant_id=str(merchant.id),
            )
            api_product = VerkkokauppaAPIClient.create_product(params=params)
            PaymentProduct.objects.update_or_create(
                id=api_product.product_id,
                defaults={
                    "merchant": merchant,
                    "reservation_unit": self.reservation_unit,
                    "sales_item_id": sales_item_pk,
                },
            )
