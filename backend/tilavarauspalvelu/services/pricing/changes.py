import dataclasses
import enum
from typing import TYPE_CHECKING

from django.db import transaction
from rest_framework.exceptions import ErrorDetail, ValidationError

from tilavarauspalvelu.enums import PaymentType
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
    from decimal import Decimal

    from tilavarauspalvelu.enums import PriceComponentKind, PriceUnit
    from tilavarauspalvelu.models import PriceOption, SalesItem, TaxLevel

    from .application_round_options import RoundOptionError
    from .price_lines import PriceLines
    from .sales_items import SalesItemError

__all__ = [
    "NewPriceComponentInput",
    "PriceComponentUpdateInput",
    "PricePreview",
    "PricePreviewError",
    "Unset",
    "preview_price_component_changes",
    "save_price_component_batch",
    "save_price_component_changes",
]


class Unset(enum.Enum):
    """The value of a field that is left out of an update. The field then keeps its saved value."""

    UNSET = enum.auto()


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class NewPriceComponentInput:
    kind: PriceComponentKind
    valid_from: datetime.date
    valid_until: datetime.date | None
    price_option: PriceOption | None
    amount: Decimal
    price_unit: PriceUnit
    can_apply_for_discount: bool
    is_adjustable: bool
    min_total_duration: datetime.timedelta | None
    max_total_duration: datetime.timedelta | None
    material_price_description_fi: str
    material_price_description_en: str
    material_price_description_sv: str
    tax_level: TaxLevel
    sales_item: SalesItem | None


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class PriceComponentUpdateInput:
    pk: int
    kind: PriceComponentKind | Unset
    valid_from: datetime.date | Unset
    valid_until: datetime.date | Unset | None
    price_option: PriceOption | Unset | None
    amount: Decimal | Unset
    price_unit: PriceUnit | Unset
    can_apply_for_discount: bool | Unset
    is_adjustable: bool | Unset
    min_total_duration: datetime.timedelta | Unset | None
    max_total_duration: datetime.timedelta | Unset | None
    material_price_description_fi: str | Unset | None
    material_price_description_en: str | Unset | None
    material_price_description_sv: str | Unset | None
    tax_level: TaxLevel | Unset
    sales_item: SalesItem | Unset | None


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
    component_inputs: list[NewPriceComponentInput | PriceComponentUpdateInput],
    deleted_component_pks: Collection[int],
) -> None:
    """
    Save a batch of changes to the components of a pricing group.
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
            component_inputs=component_inputs,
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
    component_inputs: list[NewPriceComponentInput | PriceComponentUpdateInput],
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

    :param component_inputs: The changed and new components, as in a batch save.
    :param deleted_component_pks: Primary keys of the components to leave out.
    :raises ValidationError: If a component with a pk does not belong to the pricing group,
                             or if a change breaks an edit rule of a component.
    """
    saved_components = _load_saved_components(pricing_group=pricing_group)
    components = _build_components(
        pricing_group=pricing_group,
        component_inputs=component_inputs,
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
    component_inputs: list[NewPriceComponentInput | PriceComponentUpdateInput],
    saved_components: dict[int, PriceComponent],
) -> list[PriceComponent]:
    components: list[PriceComponent] = []
    for component_input in component_inputs:
        if isinstance(component_input, NewPriceComponentInput):
            component = PriceComponent(
                pricing_group=pricing_group,
                kind=component_input.kind,
                valid_from=component_input.valid_from,
                valid_until=component_input.valid_until,
                price_option=component_input.price_option,
                amount=component_input.amount,
                price_unit=component_input.price_unit,
                can_apply_for_discount=component_input.can_apply_for_discount,
                is_adjustable=component_input.is_adjustable,
                min_total_duration=component_input.min_total_duration,
                max_total_duration=component_input.max_total_duration,
                material_price_description_fi=component_input.material_price_description_fi,
                material_price_description_en=component_input.material_price_description_en,
                material_price_description_sv=component_input.material_price_description_sv,
                tax_level=component_input.tax_level,
                sales_item=component_input.sales_item,
            )
            components.append(component)
            continue

        saved_component = saved_components.get(component_input.pk)
        if saved_component is None:
            msg = f"Price component {component_input.pk} does not belong to this pricing group."
            raise ValidationError(msg, code=error_codes.PRICE_COMPONENT_NOT_IN_PRICING_GROUP)

        kind = _given_or_saved(given=component_input.kind, saved=saved_component.kind)
        valid_from = _given_or_saved(given=component_input.valid_from, saved=saved_component.valid_from)
        valid_until = _given_or_saved(given=component_input.valid_until, saved=saved_component.valid_until)
        price_option = _given_or_saved(given=component_input.price_option, saved=saved_component.price_option)
        amount = _given_or_saved(given=component_input.amount, saved=saved_component.amount)
        price_unit = _given_or_saved(given=component_input.price_unit, saved=saved_component.price_unit)
        can_apply_for_discount = _given_or_saved(
            given=component_input.can_apply_for_discount,
            saved=saved_component.can_apply_for_discount,
        )
        is_adjustable = _given_or_saved(given=component_input.is_adjustable, saved=saved_component.is_adjustable)
        min_total_duration = _given_or_saved(
            given=component_input.min_total_duration,
            saved=saved_component.min_total_duration,
        )
        max_total_duration = _given_or_saved(
            given=component_input.max_total_duration,
            saved=saved_component.max_total_duration,
        )
        material_price_description_fi = _given_or_saved(
            given=component_input.material_price_description_fi,
            saved=saved_component.material_price_description_fi,
        )
        material_price_description_en = _given_or_saved(
            given=component_input.material_price_description_en,
            saved=saved_component.material_price_description_en,
        )
        material_price_description_sv = _given_or_saved(
            given=component_input.material_price_description_sv,
            saved=saved_component.material_price_description_sv,
        )
        tax_level = _given_or_saved(given=component_input.tax_level, saved=saved_component.tax_level)
        sales_item = _given_or_saved(given=component_input.sales_item, saved=saved_component.sales_item)

        component = PriceComponent(
            pk=saved_component.pk,
            pricing_group=pricing_group,
            kind=kind,
            valid_from=valid_from,
            valid_until=valid_until,
            price_option=price_option,
            amount=amount,
            price_unit=price_unit,
            can_apply_for_discount=can_apply_for_discount,
            is_adjustable=is_adjustable,
            min_total_duration=min_total_duration,
            max_total_duration=max_total_duration,
            material_price_description_fi=material_price_description_fi,
            material_price_description_en=material_price_description_en,
            material_price_description_sv=material_price_description_sv,
            tax_level=tax_level,
            sales_item=sales_item,
        )
        components.append(component)

    return components


def _given_or_saved[T](*, given: T | Unset, saved: T) -> T:
    if isinstance(given, Unset):
        return saved
    return given


def _validate_component_edits(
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
