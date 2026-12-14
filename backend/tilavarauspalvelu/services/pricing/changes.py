import dataclasses
from typing import TYPE_CHECKING, Any

from django.db import transaction
from rest_framework.exceptions import ErrorDetail, ValidationError

from tilavarauspalvelu.enums import PaymentType, PriceComponentKind
from tilavarauspalvelu.exceptions import PriceCalculationError
from tilavarauspalvelu.models import PriceComponent, PricingGroup
from tilavarauspalvelu.typing import error_codes

from .application_round_options import check_pricing_change_keeps_round_options
from .coverage import CoverageError, check_pricing_group_coverage
from .price_lines import build_pricing_group_price_lines
from .sales_items import check_sales_items_for_online_payments

if TYPE_CHECKING:
    import datetime
    from collections.abc import Collection

    from tilavarauspalvelu.models import PriceOption

    from .application_round_options import RoundOptionError
    from .price_lines import PriceLines
    from .sales_items import SalesItemError

__all__ = [
    "PricePreview",
    "PricePreviewError",
    "preview_price_component_changes",
    "save_price_component_batch",
    "save_price_component_changes",
]


@dataclasses.dataclass(frozen=True, slots=True)
class PricePreviewError:
    code: error_codes
    message: str
    begin: datetime.date | None
    end: datetime.date | None  # Exclusive. None means "no end".


@dataclasses.dataclass(frozen=True, slots=True)
class PricePreview:
    price_lines: PriceLines | None
    """None if the price cannot be calculated. The errors then tell why."""

    errors: list[PricePreviewError]


def save_price_component_changes(
    *,
    pricing_group: PricingGroup,
    components: Collection[PriceComponent],
    deleted_component_pks: Collection[int],
) -> None:
    """
    Save a batch of changes to the components of a pricing group.

    The batch is merged with the saved components of the group, and the result must have full coverage.
    Past components cannot change. Active components can change everything except `valid_from` and `kind`.
    A new `valid_until` of an active component must be in the future.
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

        saved_components = _load_saved_components(pricing_group=pricing_group)
        _save_component_changes(
            pricing_group=pricing_group,
            components=components,
            deleted_component_pks=deleted_component_pks,
            saved_components=saved_components,
        )


def save_price_component_batch(
    *,
    pricing_group: PricingGroup,
    component_data: list[dict[str, Any]],
    deleted_component_pks: Collection[int],
) -> None:
    """
    Save a batch of changes to the components of a pricing group from the validated input of the batch mutation.
    A field that is left out of a changed component keeps its saved value.
    The rules are the same as in `save_price_component_changes`.

    :raises ValidationError: If a component with a pk does not belong to the pricing group,
                             or if a rule of `save_price_component_changes` fails. Nothing is saved then.
    """
    with transaction.atomic():
        # Lock the group, so that two batches for the same group cannot both pass the coverage check.
        PricingGroup.objects.select_for_update().get(pk=pricing_group.pk)

        saved_components = _load_saved_components(pricing_group=pricing_group)
        components = _build_components(
            pricing_group=pricing_group,
            component_data=component_data,
            saved_components=saved_components,
        )
        _save_component_changes(
            pricing_group=pricing_group,
            components=components,
            deleted_component_pks=deleted_component_pks,
            saved_components=saved_components,
        )


def preview_price_component_changes(
    *,
    pricing_group: PricingGroup,
    component_data: list[dict[str, Any]],
    deleted_component_pks: Collection[int],
    price_option: PriceOption | None,
    begin: datetime.datetime,
    end: datetime.datetime,
) -> PricePreview:
    """
    Calculate the price lines that a reservation would get from the pricing group with a batch of unsaved changes.
    Nothing is saved. The batch must pass the same edit rules of each component as in a batch save.
    The preview also gives the errors that the save would give for the changed group as a whole,
    such as coverage errors.

    :param component_data: The validated input of the changed and new components, as in a batch save.
    :param deleted_component_pks: Primary keys of the components to leave out.
    :raises ValidationError: If a component with a pk does not belong to the pricing group,
                             or if a change breaks an edit rule of a component.
    """
    saved_components = _load_saved_components(pricing_group=pricing_group)
    components = _build_components(
        pricing_group=pricing_group,
        component_data=component_data,
        saved_components=saved_components,
    )
    _validate_component_edits(
        pricing_group=pricing_group,
        components=components,
        deleted_component_pks=deleted_component_pks,
        saved_components=saved_components,
    )

    all_components = _merge_components(
        saved_components=saved_components,
        changed_components=[component for component in components if component.pk is not None],
        new_components=[component for component in components if component.pk is None],
        deleted_component_pks=deleted_component_pks,
    )

    group_errors = _pricing_group_errors(pricing_group=pricing_group, components=all_components)
    errors: list[PricePreviewError] = []
    for group_error in group_errors:
        if isinstance(group_error, CoverageError):
            preview_error = PricePreviewError(
                code=group_error.code,
                message=group_error.message,
                begin=group_error.begin,
                end=group_error.end,
            )
        else:
            preview_error = PricePreviewError(code=group_error.code, message=group_error.message, begin=None, end=None)
        errors.append(preview_error)

    sorted_components = sorted(all_components, key=lambda component: component.valid_from)
    price_lines: PriceLines | None = None
    try:
        price_lines = build_pricing_group_price_lines(
            pricing_group=pricing_group,
            components=sorted_components,
            price_option=price_option,
            begin=begin,
            end=end,
        )
    except PriceCalculationError as error:
        calculation_error = PricePreviewError(
            code=error_codes.PRICE_CALCULATION_FAILED,
            message=str(error),
            begin=None,
            end=None,
        )
        errors.append(calculation_error)

    return PricePreview(price_lines=price_lines, errors=errors)


# Internals


def _save_component_changes(
    *,
    pricing_group: PricingGroup,
    components: Collection[PriceComponent],
    deleted_component_pks: Collection[int],
    saved_components: dict[int, PriceComponent],
) -> None:
    _validate_component_edits(
        pricing_group=pricing_group,
        components=components,
        deleted_component_pks=deleted_component_pks,
        saved_components=saved_components,
    )

    all_components = _merge_components(
        saved_components=saved_components,
        changed_components=[component for component in components if component.pk is not None],
        new_components=[component for component in components if component.pk is None],
        deleted_component_pks=deleted_component_pks,
    )
    group_errors = _pricing_group_errors(pricing_group=pricing_group, components=all_components)
    if group_errors:
        details = [ErrorDetail(error.message, code=error.code) for error in group_errors]
        raise ValidationError(details)

    PriceComponent.objects.filter(pk__in=deleted_component_pks).delete()
    # Save one by one, so that the audit log gets an entry for every component.
    for component in components:
        component.save()

    pricing_group.actions.refresh_reservation_unit_payment_products()


def _load_saved_components(*, pricing_group: PricingGroup) -> dict[int, PriceComponent]:
    saved_component_queryset = PriceComponent.objects.filter(pricing_group=pricing_group).select_related(
        "tax_level",
        "sales_item",
        "price_option",
    )
    return {component.pk: component for component in saved_component_queryset}


def _build_components(
    *,
    pricing_group: PricingGroup,
    component_data: list[dict[str, Any]],
    saved_components: dict[int, PriceComponent],
) -> list[PriceComponent]:
    components: list[PriceComponent] = []
    for data in component_data:
        pk: int | None = data.get("pk")
        saved_component = saved_components.get(pk) if pk is not None else None

        # The input validation checks the required fields only for a component without a pk.
        if pk is not None and saved_component is None:
            msg = f"Price component {pk} does not belong to this pricing group."
            raise ValidationError(msg, code=error_codes.PRICE_COMPONENT_NOT_IN_PRICING_GROUP)

        # A field that is left out of an update keeps its saved value.
        if saved_component is not None:
            component = PriceComponent(
                pk=saved_component.pk,
                pricing_group=pricing_group,
                kind=data.get("kind", saved_component.kind),
                valid_from=data.get("valid_from", saved_component.valid_from),
                valid_until=data.get("valid_until", saved_component.valid_until),
                price_option=data.get("price_option", saved_component.price_option),
                amount=data.get("amount", saved_component.amount),
                price_unit=data.get("price_unit", saved_component.price_unit),
                can_apply_for_discount=data.get("can_apply_for_discount", saved_component.can_apply_for_discount),
                is_adjustable=data.get("is_adjustable", saved_component.is_adjustable),
                min_total_duration=data.get("min_total_duration", saved_component.min_total_duration),
                max_total_duration=data.get("max_total_duration", saved_component.max_total_duration),
                material_price_description_fi=data.get(
                    "material_price_description_fi",
                    saved_component.material_price_description_fi,
                ),
                material_price_description_en=data.get(
                    "material_price_description_en",
                    saved_component.material_price_description_en,
                ),
                material_price_description_sv=data.get(
                    "material_price_description_sv",
                    saved_component.material_price_description_sv,
                ),
                tax_level=data.get("tax_level", saved_component.tax_level),
                sales_item=data.get("sales_item", saved_component.sales_item),
            )

        else:
            component = PriceComponent(
                pk=pk,
                pricing_group=pricing_group,
                kind=data.get("kind", PriceComponentKind.BASE),
                valid_from=data["valid_from"],
                valid_until=data.get("valid_until"),
                price_option=data.get("price_option"),
                amount=data["amount"],
                price_unit=data["price_unit"],
                can_apply_for_discount=data.get("can_apply_for_discount", False),
                is_adjustable=data.get("is_adjustable", True),
                min_total_duration=data.get("min_total_duration"),
                max_total_duration=data.get("max_total_duration"),
                material_price_description_fi=data.get("material_price_description_fi", ""),
                material_price_description_en=data.get("material_price_description_en", ""),
                material_price_description_sv=data.get("material_price_description_sv", ""),
                tax_level=data["tax_level"],
                sales_item=data.get("sales_item"),
            )

        components.append(component)

    return components


def _validate_component_edits(
    *,
    pricing_group: PricingGroup,
    components: Collection[PriceComponent],
    deleted_component_pks: Collection[int],
    saved_components: dict[int, PriceComponent],
) -> None:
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


def _pricing_group_errors(
    *,
    pricing_group: PricingGroup,
    components: list[PriceComponent],
) -> list[CoverageError | SalesItemError | RoundOptionError]:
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

    return [*coverage_errors, *sales_item_errors, *round_errors]
