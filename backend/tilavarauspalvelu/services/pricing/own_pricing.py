import dataclasses
from typing import TYPE_CHECKING

from django.db import transaction
from rest_framework.exceptions import ErrorDetail, ValidationError

from tilavarauspalvelu.enums import PriceComponentKind
from tilavarauspalvelu.models import PriceComponent, PricingGroup, ReservationUnit, ReservationUnitPricingGroup
from tilavarauspalvelu.typing import error_codes
from utils.date_utils import local_date

from .application_round_options import check_reservation_unit_schedule_keeps_round_options
from .changes import save_price_component_changes

if TYPE_CHECKING:
    import datetime
    from decimal import Decimal

    from tilavarauspalvelu.enums import PriceUnit
    from tilavarauspalvelu.models import SalesItem, TaxLevel

__all__ = [
    "OwnPricing",
    "save_own_pricings",
]


@dataclasses.dataclass(frozen=True, slots=True)
class OwnPricing:
    pk: int | None
    begins: datetime.date
    amount: Decimal
    price_unit: PriceUnit
    tax_level: TaxLevel
    sales_item: SalesItem | None
    can_apply_for_discount: bool
    material_price_description_fi: str
    material_price_description_en: str
    material_price_description_sv: str


def save_own_pricings(*, reservation_unit: ReservationUnit, pricings: list[OwnPricing]) -> None:
    """
    Save the active and future pricings of a reservation unit to its own pricing group.

    Each pricing is one base component that lasts until the next pricing begins.
    Future base components that are not in the given pricings are deleted.
    The pricings go to the own pricing group that the reservation unit uses on the date of the first pricing.
    If the reservation unit has no pricing group yet, or if it uses its last pricing group on that date
    and that group is shared, a new own group is made from the first pricing onward.
    If the first pricing begins before all pricing groups of the reservation unit,
    the first own pricing group moves to begin on the date of the first pricing.

    :raises ValidationError: If the reservation unit uses a shared pricing group on the date of the first pricing,
                             if a pricing begins when the next pricing group is in use,
                             if a new or moved own group breaks the price options of an application round,
                             or if the changes are not valid.
    """
    if not pricings:
        return

    sorted_pricings = sorted(pricings, key=lambda pricing: pricing.begins)
    today = local_date()

    with transaction.atomic():
        # Lock the reservation unit, so that two saves at the same time cannot both make a new own pricing group.
        ReservationUnit.objects.select_for_update().get(pk=reservation_unit.pk)

        own_row = _own_pricing_group_row(
            reservation_unit=reservation_unit,
            first_pricing_begins=sorted_pricings[0].begins,
            last_pricing_begins=sorted_pricings[-1].begins,
            today=today,
        )
        if own_row is None:
            pricing_group = PricingGroup.objects.create(
                name=reservation_unit.name,
                name_fi=reservation_unit.name_fi,
                name_en=reservation_unit.name_en,
                name_sv=reservation_unit.name_sv,
                unit_group=None,
            )
            ReservationUnitPricingGroup.objects.create(
                reservation_unit=reservation_unit,
                pricing_group=pricing_group,
                begins=sorted_pricings[0].begins,
            )

            # The new row moves the reservation unit away from a shared pricing group,
            # so its application rounds can lose price options.
            rows = list(ReservationUnitPricingGroup.objects.filter(reservation_unit=reservation_unit))
            round_errors = check_reservation_unit_schedule_keeps_round_options(
                reservation_unit_pk=reservation_unit.pk,
                rows=rows,
            )
            if round_errors:
                details = [ErrorDetail(error.message, code=error.code) for error in round_errors]
                raise ValidationError(details)
        else:
            pricing_group = own_row.pricing_group

            if sorted_pricings[0].begins < own_row.begins:
                own_row.begins = sorted_pricings[0].begins
                own_row.save(update_fields=["begins"])

                # The moved row puts the reservation unit in the own pricing group on more days,
                # which can break the price options of its application rounds.
                rows = list(ReservationUnitPricingGroup.objects.filter(reservation_unit=reservation_unit))
                round_errors = check_reservation_unit_schedule_keeps_round_options(
                    reservation_unit_pk=reservation_unit.pk,
                    rows=rows,
                )
                if round_errors:
                    details = [ErrorDetail(error.message, code=error.code) for error in round_errors]
                    raise ValidationError(details)

        valid_until_dates = [pricing.begins for pricing in sorted_pricings[1:]] + [None]
        components = [
            PriceComponent(
                pk=pricing.pk,
                pricing_group=pricing_group,
                kind=PriceComponentKind.BASE,
                valid_from=pricing.begins,
                valid_until=valid_until,
                price_option=None,
                amount=pricing.amount,
                price_unit=pricing.price_unit,
                can_apply_for_discount=pricing.can_apply_for_discount,
                material_price_description_fi=pricing.material_price_description_fi,
                material_price_description_en=pricing.material_price_description_en,
                material_price_description_sv=pricing.material_price_description_sv,
                tax_level=pricing.tax_level,
                sales_item=pricing.sales_item,
            )
            for pricing, valid_until in zip(sorted_pricings, valid_until_dates, strict=True)
        ]

        given_pks = {pricing.pk for pricing in sorted_pricings if pricing.pk is not None}
        deleted_component_pks = list(
            PriceComponent.objects
            .filter(pricing_group=pricing_group, kind=PriceComponentKind.BASE, valid_from__gt=today)
            .exclude(pk__in=given_pks)
            .values_list("pk", flat=True)
        )

        save_price_component_changes(
            pricing_group=pricing_group,
            components=components,
            deleted_component_pks=deleted_component_pks,
        )


# Internals


def _own_pricing_group_row(
    *,
    reservation_unit: ReservationUnit,
    first_pricing_begins: datetime.date,
    last_pricing_begins: datetime.date,
    today: datetime.date,
) -> ReservationUnitPricingGroup | None:
    """
    Find the active or future row of an own pricing group that is in use on the date of the first pricing.
    A pricing in the past uses the active row. A pricing before all rows uses the first row.
    None if the reservation unit has no such row, or if the row is the last one and uses a shared pricing group.

    :raises ValidationError: If the row uses a shared pricing group and the first pricing is not after it,
                             if a pricing begins when the next row is in use,
                             or if another reservation unit also uses the own pricing group.
    """
    rows = list(
        ReservationUnitPricingGroup.objects
        .filter(reservation_unit=reservation_unit)
        .select_related("pricing_group")
        .order_by("begins")
    )
    past_rows = [row for row in rows if row.begins <= today]
    future_rows = [row for row in rows if row.begins > today]
    current_and_future_rows = [*past_rows[-1:], *future_rows]

    if not current_and_future_rows:
        return None

    lookup_date = max(first_pricing_begins, today)
    index = 0
    for row_index, row in enumerate(current_and_future_rows):
        if row.begins <= lookup_date:
            index = row_index

    row = current_and_future_rows[index]
    next_row = current_and_future_rows[index + 1] if index + 1 < len(current_and_future_rows) else None

    if row.pricing_group.unit_group_id is not None:
        if next_row is not None:
            msg = (
                f"Own prices must begin on or after {next_row.begins.isoformat()}, "
                f"because the reservation unit uses a shared pricing group before that date."
            )
            raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_USES_SHARED_PRICING_GROUP)

        shared_group_in_use_on = max(row.begins, today)
        if first_pricing_begins <= shared_group_in_use_on:
            msg = (
                f"Own prices must begin after {shared_group_in_use_on.isoformat()}, "
                f"because the reservation unit uses a shared pricing group on that date."
            )
            raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_USES_SHARED_PRICING_GROUP)

        return None

    if next_row is not None and last_pricing_begins >= next_row.begins:
        msg = (
            f"Own prices must begin before {next_row.begins.isoformat()}, "
            f"because the reservation unit uses another pricing group from that date."
        )
        raise ValidationError(msg, code=error_codes.RESERVATION_UNIT_OWN_PRICING_BEGINS_IN_NEXT_PRICING_GROUP)

    reservation_unit_ids = list(
        ReservationUnitPricingGroup.objects.filter(pricing_group=row.pricing_group).values_list(
            "reservation_unit_id", flat=True
        )
    )
    row.pricing_group.validators.validate_own_group_has_one_reservation_unit(reservation_unit_ids)
    return row
