from typing import TYPE_CHECKING

from rest_framework.exceptions import ErrorDetail, ValidationError

from tilavarauspalvelu.enums import PaymentType
from tilavarauspalvelu.models import PriceComponent
from tilavarauspalvelu.typing import error_codes
from utils.date_utils import local_date

from .sales_items import check_sales_items_for_online_payments

if TYPE_CHECKING:
    import datetime
    from collections.abc import Collection

    from tilavarauspalvelu.models import PricingGroup, ReservationUnit, ReservationUnitPricingGroup

    from .application_round_options import RoundOptionError
    from .coverage import CoverageError
    from .sales_items import SalesItemError
    from .schedule import ScheduledPricingGroup

__all__ = [
    "validate_component_edits",
    "validate_component_in_pricing_group",
    "validate_no_pricing_errors",
    "validate_own_pricings_begin_after_shared_group",
    "validate_own_pricings_begin_before_next_group",
    "validate_reservation_unit_can_use_pricing_group",
    "validate_sales_items_for_payment_type",
    "validate_schedule_begin_dates",
]


def validate_no_pricing_errors(errors: Collection[CoverageError | SalesItemError | RoundOptionError]) -> None:
    """Raise all errors of the pricing checks together, so that the user sees every problem at once."""
    if errors:
        details = [ErrorDetail(error.message, code=error.code) for error in errors]
        raise ValidationError(details)


def validate_component_in_pricing_group(*, pk: int, saved_components: dict[int, PriceComponent]) -> None:
    if pk not in saved_components:
        msg = f"Price component {pk} does not belong to this pricing group."
        raise ValidationError(msg, code=error_codes.PRICE_COMPONENT_NOT_IN_PRICING_GROUP)


def validate_component_edits(
    *,
    pricing_group: PricingGroup,
    components: Collection[PriceComponent],
    deleted_component_pks: Collection[int],
    saved_components: dict[int, PriceComponent],
) -> None:
    changed_component_pks = [component.pk for component in components if component.pk is not None]
    given_pks: set[int] = set()
    for pk in [*changed_component_pks, *deleted_component_pks]:
        if pk in given_pks:
            msg = f"Price component {pk} is given more than once."
            raise ValidationError(msg, code=error_codes.PRICE_COMPONENT_GIVEN_TWICE)

        given_pks.add(pk)

    for component in components:
        if component.pk is not None:
            _validate_changed_component(
                component=component,
                saved_components=saved_components,
                pricing_group=pricing_group,
            )
        else:
            _validate_new_component(
                component=component,
                has_saved_components=bool(saved_components),
                pricing_group=pricing_group,
            )

    for pk in deleted_component_pks:
        _validate_deleted_component(pk=pk, saved_components=saved_components)


def validate_schedule_begin_dates(
    *, scheduled_pricing_groups: list[ScheduledPricingGroup], today: datetime.date
) -> None:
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


def validate_reservation_unit_can_use_pricing_group(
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


def validate_own_pricings_begin_after_shared_group(
    *,
    shared_group_row: ReservationUnitPricingGroup,
    next_row: ReservationUnitPricingGroup | None,
    first_pricing_begins: datetime.date,
    today: datetime.date,
) -> None:
    """
    The first own pricing must begin after the date when the shared pricing group is in use.
    If another pricing group comes after the shared one, the own pricings must wait for that group.
    """
    if next_row is not None:
        msg = (
            f"Own prices must begin on or after {next_row.begins.isoformat()}, "
            f"because the reservation unit uses a shared pricing group before that date."
        )
        raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_USES_SHARED_PRICING_GROUP)

    shared_group_in_use_on = max(shared_group_row.begins, today)
    if first_pricing_begins <= shared_group_in_use_on:
        msg = (
            f"Own prices must begin after {shared_group_in_use_on.isoformat()}, "
            f"because the reservation unit uses a shared pricing group on that date."
        )
        raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_USES_SHARED_PRICING_GROUP)


def validate_own_pricings_begin_before_next_group(
    *,
    next_row: ReservationUnitPricingGroup | None,
    last_pricing_begins: datetime.date,
) -> None:
    if next_row is not None and last_pricing_begins >= next_row.begins:
        msg = (
            f"Own prices must begin before {next_row.begins.isoformat()}, "
            f"because the reservation unit uses another pricing group from that date."
        )
        raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_OWN_PRICING_BEGINS_IN_NEXT_PRICING_GROUP)


def validate_sales_items_for_payment_type(
    *, reservation_unit: ReservationUnit, payment_type: PaymentType | None
) -> None:
    """
    Check that the reservation unit can use the given payment type with its pricing groups.

    :raises ValidationError: If the payment type is online, and a paid component of the reservation unit's
                             active or future pricing groups has no sales item.
    """
    if payment_type not in PaymentType.requires_verkkokauppa or reservation_unit.pk is None:
        return

    today = local_date()
    rows = list(reservation_unit.reservation_unit_pricing_groups.order_by("begins"))
    past_or_active_rows = [row for row in rows if row.begins <= today]
    current_rows = past_or_active_rows[-1:] + [row for row in rows if row.begins > today]
    pricing_group_ids = {row.pricing_group_id for row in current_rows}

    components = PriceComponent.objects.filter(pricing_group_id__in=pricing_group_ids)

    errors = check_sales_items_for_online_payments(
        components=components,
        online_reservation_unit_names=[reservation_unit.name],
    )
    if errors:
        raise ValidationError(errors[0].message, code=errors[0].code)


# Internals


def _validate_changed_component(
    *,
    component: PriceComponent,
    saved_components: dict[int, PriceComponent],
    pricing_group: PricingGroup,
) -> None:
    validate_component_in_pricing_group(pk=component.pk, saved_components=saved_components)
    saved_component = saved_components[component.pk]

    component.pricing_group = pricing_group
    saved_component.validators.validate_change(component)

    component.validators.validate_amount_not_negative()
    component.validators.validate_valid_from_before_valid_until()
    component.validators.validate_discount_only_when_paid()
    component.validators.validate_base_is_adjustable()
    component.validators.validate_total_duration_positive()
    component.validators.validate_min_total_duration_before_max()
    component.validators.validate_base_has_no_conditions()
    component.validators.validate_sales_item_matches_tax_level()

    component.validators.validate_option_belongs_to_pricing_group_unit_group()
    if component.price_option_id != saved_component.price_option_id:
        component.validators.validate_option_is_active()


def _validate_new_component(
    *,
    component: PriceComponent,
    has_saved_components: bool,
    pricing_group: PricingGroup,
) -> None:
    component.validators.validate_new_begins_in_future(has_saved_components=has_saved_components)

    component.pricing_group = pricing_group
    component.validators.validate_amount_not_negative()
    component.validators.validate_valid_from_before_valid_until()
    component.validators.validate_discount_only_when_paid()
    component.validators.validate_base_is_adjustable()
    component.validators.validate_total_duration_positive()
    component.validators.validate_min_total_duration_before_max()
    component.validators.validate_base_has_no_conditions()
    component.validators.validate_sales_item_matches_tax_level()

    component.validators.validate_option_belongs_to_pricing_group_unit_group()
    component.validators.validate_option_is_active()


def _validate_deleted_component(*, pk: int, saved_components: dict[int, PriceComponent]) -> None:
    validate_component_in_pricing_group(pk=pk, saved_components=saved_components)
    saved_component = saved_components[pk]
    saved_component.validators.validate_can_delete()
