import dataclasses
from typing import TYPE_CHECKING

from django.db import models, transaction
from rest_framework.exceptions import ErrorDetail, ValidationError

from tilavarauspalvelu.enums import PaymentType
from tilavarauspalvelu.models import (
    PriceComponent,
    PricingGroup,
    ReservationPriceLine,
    ReservationUnit,
    ReservationUnitPricingGroup,
    UnitGroup,
)
from tilavarauspalvelu.typing import error_codes
from utils.date_utils import local_date

from .application_round_options import check_reservation_unit_schedule_keeps_round_options
from .coverage import check_pricing_group_coverage
from .sales_items import check_sales_items_for_online_payments

if TYPE_CHECKING:
    import datetime

    from .application_round_options import RoundOptionError
    from .coverage import CoverageError
    from .sales_items import SalesItemError

__all__ = [
    "ScheduledPricingGroup",
    "save_pricing_group_schedule",
]


@dataclasses.dataclass(frozen=True, slots=True)
class ScheduledPricingGroup:
    pricing_group: PricingGroup
    begins: datetime.date


def save_pricing_group_schedule(
    *,
    reservation_unit: ReservationUnit,
    scheduled_pricing_groups: list[ScheduledPricingGroup],
) -> None:
    """
    Replace the future pricing group rows of the reservation unit with the given ones.

    The row that is active today does not change, and each given row must begin after today.
    A row can use a shared pricing group whose unit group has the unit of the reservation unit,
    or an own pricing group that the reservation unit already uses.
    An own pricing group that has no rows left is deleted, if no reservation has prices from it.

    :raises ValidationError: If a rule above, the coverage check, the sales item check for online payments,
                             or the application round check fails. Nothing is saved then.
    """
    today = local_date()

    with transaction.atomic():
        # Lock the reservation unit, so that two schedule changes cannot both pass the checks.
        # The lock lets other requests add rows that point to the reservation unit, such as reservations.
        locked_reservation_unit = ReservationUnit.objects.select_for_update(no_key=True).get(pk=reservation_unit.pk)

        saved_rows = list(
            ReservationUnitPricingGroup.objects
            .filter(reservation_unit=locked_reservation_unit)
            .select_related("pricing_group")
            .order_by("begins")
        )

        # Lock the saved and the scheduled pricing groups, so that a batch save of their components
        # cannot pass at the same time, and cannot save components to an own pricing group that this save deletes.
        saved_pricing_group_pks = {row.pricing_group_id for row in saved_rows}
        scheduled_pricing_group_pks = {
            scheduled_pricing_group.pricing_group.pk for scheduled_pricing_group in scheduled_pricing_groups
        }
        locked_pricing_groups = PricingGroup.objects.select_for_update().filter(
            pk__in=saved_pricing_group_pks | scheduled_pricing_group_pks
        )
        list(locked_pricing_groups.order_by("pk"))

        past_rows = [row for row in saved_rows if row.begins <= today]
        future_rows = [row for row in saved_rows if row.begins > today]

        _validate_begin_dates(scheduled_pricing_groups=scheduled_pricing_groups, today=today)

        own_pricing_group_pks = {row.pricing_group_id for row in saved_rows if row.pricing_group.unit_group_id is None}
        scheduled_unit_group_pks = {
            scheduled_pricing_group.pricing_group.unit_group_id
            for scheduled_pricing_group in scheduled_pricing_groups
            if scheduled_pricing_group.pricing_group.unit_group_id is not None
        }
        usable_unit_group_pks = set(
            UnitGroup.objects.filter(
                pk__in=scheduled_unit_group_pks, units=locked_reservation_unit.unit_id
            ).values_list("pk", flat=True)
        )
        for scheduled_pricing_group in scheduled_pricing_groups:
            _validate_reservation_unit_can_use(
                pricing_group=scheduled_pricing_group.pricing_group,
                own_pricing_group_pks=own_pricing_group_pks,
                usable_unit_group_pks=usable_unit_group_pks,
            )

        saved_future_rows = {(row.pricing_group_id, row.begins): row for row in future_rows}
        new_future_rows: list[ReservationUnitPricingGroup] = []
        for scheduled_pricing_group in scheduled_pricing_groups:
            key = (scheduled_pricing_group.pricing_group.pk, scheduled_pricing_group.begins)
            row = saved_future_rows.get(key)
            if row is None:
                row = ReservationUnitPricingGroup(
                    reservation_unit=locked_reservation_unit,
                    pricing_group=scheduled_pricing_group.pricing_group,
                    begins=scheduled_pricing_group.begins,
                )
            new_future_rows.append(row)

        _validate_schedule(
            reservation_unit=locked_reservation_unit,
            rows=[*past_rows, *new_future_rows],
        )

        kept_row_pks = {row.pk for row in new_future_rows if row.pk is not None}
        removed_rows = [row for row in future_rows if row.pk not in kept_row_pks]

        # Save one by one, so that the audit log gets an entry for every row.
        for row in removed_rows:
            row.delete()
        for row in new_future_rows:
            if row.pk is None:
                row.save()

        removed_own_pricing_group_pks = {
            row.pricing_group_id for row in removed_rows if row.pricing_group.unit_group_id is None
        }
        _delete_unused_own_pricing_groups(pricing_group_pks=removed_own_pricing_group_pks)


# Internals


def _validate_begin_dates(*, scheduled_pricing_groups: list[ScheduledPricingGroup], today: datetime.date) -> None:
    begin_dates: set[datetime.date] = set()
    for scheduled_pricing_group in scheduled_pricing_groups:
        begins = scheduled_pricing_group.begins
        if begins <= today:
            msg = f"Pricing group must begin after today, not on {begins.isoformat()}."
            raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_PRICING_GROUP_BEGINS_NOT_IN_FUTURE)

        if begins in begin_dates:
            msg = f"Two pricing groups begin on {begins.isoformat()}."
            raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_PRICING_GROUP_BEGINS_TWICE)

        begin_dates.add(begins)


def _validate_reservation_unit_can_use(
    *,
    pricing_group: PricingGroup,
    own_pricing_group_pks: set[int],
    usable_unit_group_pks: set[int],
) -> None:
    if pricing_group.unit_group_id is None:
        can_use = pricing_group.pk in own_pricing_group_pks
    else:
        can_use = pricing_group.unit_group_id in usable_unit_group_pks

    if not can_use:
        msg = (
            f"Reservation unit cannot use pricing group {pricing_group.pk}. "
            f"The pricing group must be shared with the unit of the reservation unit, or be its own pricing group."
        )
        raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_CANNOT_USE_PRICING_GROUP)


def _validate_schedule(*, reservation_unit: ReservationUnit, rows: list[ReservationUnitPricingGroup]) -> None:
    """
    Check the pricing groups of the new rows. The saved rows passed these checks when they were saved.

    :param rows: All pricing group rows of the reservation unit after the change.
    """
    new_rows = [row for row in rows if row.pk is None]
    new_pricing_group_pks = {row.pricing_group_id for row in new_rows}

    component_queryset = PriceComponent.objects.filter(pricing_group__in=new_pricing_group_pks)
    components = list(component_queryset.select_related("price_option").order_by("pk"))
    other_reservation_unit_rows = list(
        ReservationUnitPricingGroup.objects.filter(pricing_group__in=new_pricing_group_pks).exclude(
            reservation_unit=reservation_unit
        )
    )

    errors: list[CoverageError | SalesItemError | RoundOptionError] = []
    for pricing_group_pk in sorted(new_pricing_group_pks):
        group_components = [component for component in components if component.pricing_group_id == pricing_group_pk]
        begin_dates = [
            row.begins for row in [*rows, *other_reservation_unit_rows] if row.pricing_group_id == pricing_group_pk
        ]
        errors += check_pricing_group_coverage(components=group_components, reservation_unit_begin_dates=begin_dates)

    if reservation_unit.payment_type in PaymentType.requires_verkkokauppa:
        # The reservation unit uses a component only if the component is valid on or after the date
        # when the first new row of its pricing group begins.
        first_begin_dates: dict[int, datetime.date] = {}
        for row in new_rows:
            first_begins = first_begin_dates.get(row.pricing_group_id, row.begins)
            first_begin_dates[row.pricing_group_id] = min(first_begins, row.begins)

        used_components = [
            component
            for component in components
            if component.valid_until is None or component.valid_until > first_begin_dates[component.pricing_group_id]
        ]
        errors += check_sales_items_for_online_payments(
            components=used_components,
            online_reservation_unit_names=[reservation_unit.name],
        )

    errors += check_reservation_unit_schedule_keeps_round_options(reservation_unit_pk=reservation_unit.pk, rows=rows)

    if errors:
        details = [ErrorDetail(error.message, code=error.code) for error in errors]
        raise ValidationError(details)


def _delete_unused_own_pricing_groups(*, pricing_group_pks: set[int]) -> None:
    """Delete the own pricing groups that have no rows, and from which no reservation has prices."""
    rows = ReservationUnitPricingGroup.objects.filter(pricing_group=models.OuterRef("pk"))
    price_lines = ReservationPriceLine.objects.filter(price_component__pricing_group=models.OuterRef("pk"))
    unused_pricing_groups = (
        PricingGroup.objects
        .filter(pk__in=pricing_group_pks, unit_group__isnull=True)
        .exclude(models.Exists(rows))
        .exclude(models.Exists(price_lines))
    )
    # Delete one by one, so that the audit log gets an entry for every group.
    for pricing_group in unused_pricing_groups:
        pricing_group.delete()
