from __future__ import annotations

from typing import TYPE_CHECKING

from django.db import transaction
from rest_framework.exceptions import ErrorDetail, ValidationError

from tilavarauspalvelu.enums import PaymentType
from tilavarauspalvelu.models import PriceComponent, PricingGroup
from tilavarauspalvelu.typing import error_codes

from .application_round_options import check_pricing_change_keeps_round_options
from .coverage import check_pricing_group_coverage
from .sales_items import check_sales_items_for_online_payments

if TYPE_CHECKING:
    from collections.abc import Collection

    from .application_round_options import RoundOptionError
    from .coverage import CoverageError
    from .sales_items import SalesItemError

__all__ = [
    "save_price_component_changes",
]


def save_price_component_changes(
    *,
    pricing_group: PricingGroup,
    components: Collection[PriceComponent],
    deleted_component_pks: Collection[int],
) -> None:
    """
    Save a batch of changes to the components of a pricing group.

    The batch is merged with the saved components of the group, and the result must have full coverage.
    Past components cannot change. Active components can only get a new `valid_until` in the future.
    Future components can change freely. New components must begin in the future,
    unless the group has no saved components yet.

    :param pricing_group: The pricing group to change.
    :param components: Changed components (with a pk) and new components (without a pk). Not saved yet.
    :param deleted_component_pks: Primary keys of the components to delete.
    :raises ValidationError: If an edit rule, a constraint, the coverage check, the application round check,
                             or the sales item check for online payments fails. Nothing is saved then.
    """
    with transaction.atomic():
        # Lock the group, so that two batches for the same group cannot both pass the coverage check.
        PricingGroup.objects.select_for_update().get(pk=pricing_group.pk)

        saved_component_queryset = PriceComponent.objects.filter(pricing_group=pricing_group).select_related(
            "price_option"
        )
        saved_components = {component.pk: component for component in saved_component_queryset}

        changed_components = [component for component in components if component.pk is not None]
        new_components = [component for component in components if component.pk is None]

        for component in changed_components:
            _validate_changed_component(
                component=component,
                saved_components=saved_components,
                pricing_group=pricing_group,
            )

        for component in new_components:
            _validate_new_component(
                component=component,
                has_saved_components=bool(saved_components),
                pricing_group=pricing_group,
            )

        for pk in deleted_component_pks:
            _validate_deleted_component(pk=pk, saved_components=saved_components)

        all_components = _merge_components(
            saved_components=saved_components,
            changed_components=changed_components,
            new_components=new_components,
            deleted_component_pks=deleted_component_pks,
        )
        _validate_pricing_group(pricing_group=pricing_group, components=all_components)

        PriceComponent.objects.filter(pk__in=deleted_component_pks).delete()
        # Save one by one, so that the audit log gets an entry for every component.
        for component in components:
            component.save()

        pricing_group.actions.refresh_reservation_unit_payment_products()


# Internals


def _validate_changed_component(
    *,
    component: PriceComponent,
    saved_components: dict[int, PriceComponent],
    pricing_group: PricingGroup,
) -> None:
    saved_component = saved_components.get(component.pk)
    if saved_component is None:
        msg = f"Price component {component.pk} does not belong to this pricing group."
        raise ValidationError(msg, code=error_codes.PRICE_COMPONENT_NOT_IN_PRICING_GROUP)

    component.pricing_group = pricing_group
    saved_component.validators.validate_change(component)

    component.validators.validate_amount_not_negative()
    component.validators.validate_valid_from_before_valid_until()
    component.validators.validate_discount_only_when_paid()
    component.validators.validate_base_is_adjustable()
    component.validators.validate_total_duration_positive()
    component.validators.validate_min_total_duration_before_max()
    component.validators.validate_base_has_no_conditions()
    component.validators.validate_total_duration_surcharge_is_fixed()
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
    component.validators.validate_total_duration_surcharge_is_fixed()
    component.validators.validate_sales_item_matches_tax_level()

    component.validators.validate_option_belongs_to_pricing_group_unit_group()
    component.validators.validate_option_is_active()


def _validate_deleted_component(*, pk: int, saved_components: dict[int, PriceComponent]) -> None:
    saved_component = saved_components.get(pk)
    if saved_component is None:
        msg = f"Price component {pk} does not belong to this pricing group."
        raise ValidationError(msg, code=error_codes.PRICE_COMPONENT_NOT_IN_PRICING_GROUP)

    saved_component.validators.validate_can_delete()


def _merge_components(
    *,
    saved_components: dict[int, PriceComponent],
    changed_components: list[PriceComponent],
    new_components: list[PriceComponent],
    deleted_component_pks: Collection[int],
) -> list[PriceComponent]:
    deleted_pks = set(deleted_component_pks)
    merged_components = {pk: component for pk, component in saved_components.items() if pk not in deleted_pks}
    for component in changed_components:
        merged_components[component.pk] = component

    return [*merged_components.values(), *new_components]


def _validate_pricing_group(*, pricing_group: PricingGroup, components: list[PriceComponent]) -> None:
    reservation_unit_rows = list(pricing_group.reservation_unit_pricing_groups.select_related("reservation_unit"))
    coverage_errors = check_pricing_group_coverage(
        components=components,
        reservation_unit_begin_dates=[row.begins for row in reservation_unit_rows],
    )
    sales_item_errors = check_sales_items_for_online_payments(
        components=components,
        online_reservation_unit_names=[
            row.reservation_unit.name
            for row in reservation_unit_rows
            if row.reservation_unit.payment_type in PaymentType.requires_verkkokauppa
        ],
    )
    # An own pricing group offers no price options, and its reservation units do not change here.
    # So a change to its components cannot change the options of an application round.
    round_errors: list[RoundOptionError] = []
    if pricing_group.unit_group_id is not None:
        round_errors = check_pricing_change_keeps_round_options(
            pricing_group=pricing_group,
            components=components,
            reservation_unit_rows=None,
        )

    errors: list[CoverageError | SalesItemError | RoundOptionError] = [
        *coverage_errors,
        *sales_item_errors,
        *round_errors,
    ]
    if errors:
        details = [ErrorDetail(error.message, code=error.code) for error in errors]
        raise ValidationError(details)
