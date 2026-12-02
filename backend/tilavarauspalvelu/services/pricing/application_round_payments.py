from __future__ import annotations

import dataclasses
import datetime
from typing import TYPE_CHECKING

from django.db import models

from tilavarauspalvelu.enums import PriceComponentKind
from tilavarauspalvelu.models import PriceComponent, ReservationUnitPricingGroup

if TYPE_CHECKING:
    from collections.abc import Collection

__all__ = [
    "find_paid_reservation_unit_pks",
]


def find_paid_reservation_unit_pks(
    *,
    reservation_unit_pks: Collection[int],
    period_begin: datetime.date,
    period_end: datetime.date,
) -> set[int]:
    """
    Find the reservation units that are paid in an application round's reservation period.

    A reservation unit is paid if its pricing group has an active base price over zero
    on some day of the period. A price for a deactivated price option does not count.

    :param period_end: The last day of the period, inclusive.
    """
    period_end_exclusive = period_end + datetime.timedelta(days=1)

    rows = ReservationUnitPricingGroup.objects.filter(
        reservation_unit__in=reservation_unit_pks, begins__lt=period_end_exclusive
    ).order_by("reservation_unit", "begins")

    rows_by_reservation_unit: dict[int, list[ReservationUnitPricingGroup]] = {}
    for row in rows:
        rows_by_reservation_unit.setdefault(row.reservation_unit_id, []).append(row)

    spans: list[_PricingGroupSpan] = []
    for reservation_unit_pk, unit_rows in rows_by_reservation_unit.items():
        next_begins = [row.begins for row in unit_rows[1:]] + [period_end_exclusive]
        for row, next_row_begins in zip(unit_rows, next_begins, strict=True):
            span_begin = max(row.begins, period_begin)
            span_end = min(next_row_begins, period_end_exclusive)
            if span_begin >= span_end:
                continue

            span = _PricingGroupSpan(
                reservation_unit_pk=reservation_unit_pk,
                pricing_group_pk=row.pricing_group_id,
                begin=span_begin,
                end=span_end,
            )
            spans.append(span)

    pricing_group_pks = {span.pricing_group_pk for span in spans}
    paid_components = list(
        PriceComponent.objects
        .filter(models.Q(valid_until__isnull=True) | models.Q(valid_until__gt=period_begin))
        .filter(models.Q(price_option__isnull=True) | models.Q(price_option__is_active=True))
        .filter(
            pricing_group__in=pricing_group_pks,
            kind=PriceComponentKind.BASE,
            amount__gt=0,
            valid_from__lt=period_end_exclusive,
        )
    )

    paid_reservation_unit_pks: set[int] = set()
    for span in spans:
        for component in paid_components:
            if component.pricing_group_id != span.pricing_group_pk:
                continue
            if component.valid_from >= span.end:
                continue
            if component.valid_until is not None and component.valid_until <= span.begin:
                continue

            paid_reservation_unit_pks.add(span.reservation_unit_pk)
            break

    return paid_reservation_unit_pks


# Internals


@dataclasses.dataclass(frozen=True, slots=True)
class _PricingGroupSpan:
    """The days when a reservation unit uses a pricing group, inside the reservation period."""

    reservation_unit_pk: int
    pricing_group_pk: int
    begin: datetime.date
    end: datetime.date  # Exclusive
