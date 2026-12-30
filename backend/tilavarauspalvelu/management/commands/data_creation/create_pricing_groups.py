import dataclasses
import datetime
import uuid
from collections import defaultdict
from decimal import Decimal
from typing import TYPE_CHECKING, NamedTuple

from whenever import Instant

from tilavarauspalvelu.enums import (
    ApplicationFormType,
    PaymentType,
    PriceComponentKind,
    PriceUnit,
    ReservationTypeChoice,
)
from tilavarauspalvelu.models import (
    PaymentProduct,
    PriceComponent,
    PriceOption,
    PricingGroup,
    Reservation,
    ReservationPriceLine,
    ReservationUnit,
    ReservationUnitPricingGroup,
    SalesItem,
    UnitGroup,
)
from tilavarauspalvelu.services.pricing.price_calculation import load_pricing_data
from tilavarauspalvelu.services.pricing.price_lines import build_price_lines_with_data
from utils.date_utils import local_date, local_date_of

from .utils import with_logs

if TYPE_CHECKING:
    from tilavarauspalvelu.models import TaxLevel

    from .utils import TaxLevelKey


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class OwnPrice:
    """One base price of a reservation unit. It lasts until the next own price of the same reservation unit begins."""

    reservation_unit: ReservationUnit
    begins: datetime.date
    amount: Decimal
    price_unit: PriceUnit
    tax_level: TaxLevel
    can_apply_for_discount: bool = False
    material_price_description_fi: str = ""
    material_price_description_en: str = ""
    material_price_description_sv: str = ""


def create_own_prices(prices: list[OwnPrice]) -> None:
    """
    Make an own pricing group for each reservation unit in the given prices, with one base component for each price.
    The paid components of a reservation unit that is paid online get the sales item of their tax level.
    The reservation units must be saved first.
    """
    prices_by_reservation_unit: dict[int, list[OwnPrice]] = defaultdict(list)
    reservation_units: dict[int, ReservationUnit] = {}
    for price in prices:
        prices_by_reservation_unit[price.reservation_unit.pk].append(price)
        reservation_units[price.reservation_unit.pk] = price.reservation_unit

    pricing_groups = {
        pk: PricingGroup(
            name=reservation_unit.name,
            name_fi=reservation_unit.name_fi,
            name_en=reservation_unit.name_en,
            name_sv=reservation_unit.name_sv,
            unit_group=None,
        )
        for pk, reservation_unit in reservation_units.items()
    }
    PricingGroup.objects.bulk_create(pricing_groups.values())

    sales_items: dict[int, SalesItem] = {}
    reservation_unit_pricing_groups: list[ReservationUnitPricingGroup] = []
    components: list[PriceComponent] = []

    for pk, unit_prices in prices_by_reservation_unit.items():
        reservation_unit = reservation_units[pk]
        pricing_group = pricing_groups[pk]
        sorted_prices = sorted(unit_prices, key=lambda price: price.begins)
        is_paid_online = reservation_unit.payment_type in PaymentType.requires_verkkokauppa

        reservation_unit_pricing_group = ReservationUnitPricingGroup(
            reservation_unit=reservation_unit,
            pricing_group=pricing_group,
            begins=sorted_prices[0].begins,
        )
        reservation_unit_pricing_groups.append(reservation_unit_pricing_group)

        valid_until_dates = [price.begins for price in sorted_prices[1:]] + [None]
        for price, valid_until in zip(sorted_prices, valid_until_dates, strict=True):
            sales_item: SalesItem | None = None
            if is_paid_online and price.amount > 0:
                if price.tax_level.pk not in sales_items:
                    sales_items[price.tax_level.pk] = get_or_create_sales_item(tax_level=price.tax_level)
                sales_item = sales_items[price.tax_level.pk]

            component = PriceComponent(
                pricing_group=pricing_group,
                kind=PriceComponentKind.BASE,
                valid_from=price.begins,
                valid_until=valid_until,
                price_option=None,
                amount=price.amount,
                price_unit=price.price_unit,
                can_apply_for_discount=price.can_apply_for_discount and price.amount > 0,
                material_price_description_fi=price.material_price_description_fi,
                material_price_description_en=price.material_price_description_en,
                material_price_description_sv=price.material_price_description_sv,
                tax_level=price.tax_level,
                sales_item=sales_item,
            )
            components.append(component)

    ReservationUnitPricingGroup.objects.bulk_create(reservation_unit_pricing_groups)
    PriceComponent.objects.bulk_create(components)


def create_payment_product(*, reservation_unit: ReservationUnit, product_id: str) -> None:
    """
    Make the verkkokauppa product of the reservation unit with the given id, for the sales item of its pricing.
    The id is of a product in the test verkkokauppa. The pricing must be saved first.
    """
    component = PriceComponent.objects.filter(
        pricing_group__reservation_unit_pricing_groups__reservation_unit=reservation_unit,
        sales_item__isnull=False,
    ).first()

    PaymentProduct.objects.update_or_create(
        id=product_id,
        defaults={
            "merchant": reservation_unit.actions.get_merchant(),
            "reservation_unit": reservation_unit,
            "sales_item": component.sales_item if component is not None else None,
        },
    )


def create_payment_products(*, reservation_units: list[ReservationUnit]) -> None:
    """
    Make a made-up verkkokauppa product for each sales item in the pricing of each reservation unit.
    The pricings must be saved first.
    """
    merchants = {reservation_unit.pk: reservation_unit.actions.get_merchant() for reservation_unit in reservation_units}

    pairs = (
        ReservationUnitPricingGroup.objects
        .filter(reservation_unit__in=reservation_units, pricing_group__components__sales_item__isnull=False)
        # The default ordering has 'begins', and 'distinct()' would then keep a pair once for each begin date.
        .order_by()
        .values_list("reservation_unit_id", "pricing_group__components__sales_item_id")
        .distinct()
    )

    products = [
        PaymentProduct(
            id=uuid.uuid4(),
            merchant=merchants[reservation_unit_pk],
            reservation_unit_id=reservation_unit_pk,
            sales_item_id=sales_item_pk,
        )
        for reservation_unit_pk, sales_item_pk in pairs
        if merchants[reservation_unit_pk] is not None
    ]
    PaymentProduct.objects.bulk_create(products)


@with_logs
def _create_shared_pricing_group(*, tax_levels: dict[TaxLevelKey, TaxLevel]) -> None:
    general_tax_level = tax_levels["general"]
    sales_item = get_or_create_sales_item(tax_level=general_tax_level)
    shared_pricing_group = _move_to_shared_pricing_group(tax_level=general_tax_level, sales_item=sales_item)
    _move_sports_round_to_shared_pricing_group(tax_level=general_tax_level, sales_item=sales_item)
    _create_unused_shared_pricing_group(tax_level=general_tax_level, sales_item=sales_item)
    if shared_pricing_group is not None:
        _move_from_shared_pricing_group_to_own_prices(
            pricing_group=shared_pricing_group,
            tax_level=general_tax_level,
            sales_item=sales_item,
        )
        _schedule_shared_pricing_group(pricing_group=shared_pricing_group)


def get_or_create_sales_item(*, tax_level: TaxLevel) -> SalesItem:
    """Get or make one sales item for the tax level. The material is made up for the test data."""
    sales_item, _ = SalesItem.objects.get_or_create(
        material=f"{10_000_000 + tax_level.pk}",
        defaults={
            "name": f"Tilavuokrat, {tax_level.name}",
            "main_ledger_account": "340025",
            "tax_level": tax_level,
        },
    )
    return sales_item


@with_logs
def _create_reservation_price_lines() -> None:
    """
    Give each reservation without price lines the price lines of the price calculation, and its price from them.
    A reservation in a shared pricing group without a price option uses the first option of the group by name.
    Reservations that staff make are free, so their lines are overridden to zero.
    """
    reservations = list(
        Reservation.objects
        .filter(price_lines__isnull=True)
        .select_related("reservation_unit", "price_option")
        .order_by("pk")
    )
    reservation_unit_pks = {reservation.reservation_unit_id for reservation in reservations}
    pricing_data = load_pricing_data(reservation_unit_pks=reservation_unit_pks)

    default_options: dict[int, PriceOption] = {}
    for component in PriceComponent.objects.filter(price_option__isnull=False).select_related("price_option"):
        option = component.price_option
        if option is None:  # The query excludes these.
            continue

        current_option = default_options.get(component.pricing_group_id)
        if current_option is None or option.name < current_option.name:
            default_options[component.pricing_group_id] = option

    price_lines: list[ReservationPriceLine] = []

    for reservation in reservations:
        price_option = reservation.price_option
        if price_option is None:
            begin_date = local_date_of(reservation.begins_at)
            pricing_group_row = pricing_data.pricing_group_row(
                reservation_unit_pk=reservation.reservation_unit_id,
                on_date=begin_date,
            )
            price_option = default_options.get(pricing_group_row.pricing_group_id)

        reservation_price_lines = build_price_lines_with_data(
            pricing_data=pricing_data,
            reservation_unit=reservation.reservation_unit,
            price_option=price_option,
            begin=Instant(reservation.begins_at),
            end=Instant(reservation.ends_at),
        )

        is_free = reservation.type in ReservationTypeChoice.types_that_staff_can_create
        for line in reservation_price_lines.lines:
            line.reservation = reservation
            if is_free:
                line.override_amount = Decimal(0)
            price_lines.append(line)

    ReservationPriceLine.objects.bulk_create(price_lines, batch_size=1000)


# Internals


def _move_to_shared_pricing_group(*, tax_level: TaxLevel, sales_item: SalesItem) -> PricingGroup | None:
    """
    Make a shared pricing group with two age price options, one sports event price option,
    a price change in the future and a surcharge for all options,
    and move two paid reservation units of the pricing unit group from their own pricing groups to it.
    Reservations of 6 hours or more get one more surcharge.
    The moved reservation units allow reservations of up to 8 hours, so that a customer can book one.
    """
    unit_group = UnitGroup.objects.used_for_pricing().first()
    if unit_group is None:
        return None

    reservation_units = list(
        ReservationUnit.objects
        .filter(
            unit__unit_groups=unit_group,
            reservation_unit_pricing_groups__pricing_group__components__amount__gt=0,
        )
        # The reservation units of the application rounds keep the pricing that their rounds are made for.
        .exclude(application_rounds__isnull=False)
        .distinct()
        .order_by("pk")[:2]
    )
    if not reservation_units:
        return None

    for reservation_unit in reservation_units:
        reservation_unit.payment_type = PaymentType.ONLINE
        reservation_unit.max_reservation_duration = datetime.timedelta(hours=8)
    ReservationUnit.objects.bulk_update(reservation_units, fields=["payment_type", "max_reservation_duration"])

    own_rows = ReservationUnitPricingGroup.objects.filter(reservation_unit__in=reservation_units)
    own_pricing_group_pks = list(own_rows.values_list("pricing_group", flat=True))

    # The shared group begins when the own groups began, so that it covers the existing reservations.
    begins = min(own_rows.values_list("begins", flat=True))
    price_change = local_date() + datetime.timedelta(days=60)

    own_rows.delete()
    PricingGroup.objects.filter(pk__in=own_pricing_group_pks).delete()

    price_options = _get_or_create_age_price_options(unit_group=unit_group)

    sports_event_option = PriceOption.objects.create(
        unit_group=unit_group,
        name="Urheilutapahtumat",
        name_fi="Urheilutapahtumat",
        name_en="Sports events",
        name_sv="Idrottsevenemang",
        description="Kilpailut ja ottelut",
        description_fi="Kilpailut ja ottelut",
        description_en="Competitions and matches",
        description_sv="Tävlingar och matcher",
        is_sports_event=True,
    )

    pricing_group = PricingGroup.objects.create(
        name="Liikunta, hintaryhmä 1",
        name_fi="Liikunta, hintaryhmä 1",
        name_en="Sports, price category 1",
        name_sv="Idrott, priskategori 1",
        unit_group=unit_group,
    )

    PriceComponent.objects.bulk_create([
        PriceComponent(
            pricing_group=pricing_group,
            kind=PriceComponentKind.BASE,
            valid_from=begins,
            valid_until=price_change,
            price_option=price_options.adults,
            amount=Decimal(20),
            price_unit=PriceUnit.PER_HOUR,
            tax_level=tax_level,
            sales_item=sales_item,
        ),
        PriceComponent(
            pricing_group=pricing_group,
            kind=PriceComponentKind.BASE,
            valid_from=price_change,
            valid_until=None,
            price_option=price_options.adults,
            amount=Decimal(25),
            price_unit=PriceUnit.PER_HOUR,
            tax_level=tax_level,
            sales_item=sales_item,
        ),
        PriceComponent(
            pricing_group=pricing_group,
            kind=PriceComponentKind.BASE,
            valid_from=begins,
            valid_until=None,
            price_option=price_options.juniors,
            amount=Decimal(10),
            price_unit=PriceUnit.PER_HOUR,
            tax_level=tax_level,
            sales_item=sales_item,
            can_apply_for_discount=True,
        ),
        PriceComponent(
            pricing_group=pricing_group,
            kind=PriceComponentKind.BASE,
            valid_from=begins,
            valid_until=None,
            price_option=sports_event_option,
            amount=Decimal(40),
            price_unit=PriceUnit.PER_HOUR,
            tax_level=tax_level,
            sales_item=sales_item,
        ),
        PriceComponent(
            pricing_group=pricing_group,
            kind=PriceComponentKind.SURCHARGE,
            valid_from=begins,
            valid_until=None,
            price_option=None,
            amount=Decimal(5),
            price_unit=PriceUnit.PER_HOUR,
            tax_level=tax_level,
            sales_item=sales_item,
        ),
        PriceComponent(
            pricing_group=pricing_group,
            kind=PriceComponentKind.SURCHARGE,
            valid_from=begins,
            valid_until=None,
            price_option=None,
            amount=Decimal(20),
            price_unit=PriceUnit.FIXED,
            min_total_duration=datetime.timedelta(hours=6),
            tax_level=tax_level,
            sales_item=sales_item,
        ),
    ])

    ReservationUnitPricingGroup.objects.bulk_create([
        ReservationUnitPricingGroup(
            reservation_unit=reservation_unit,
            pricing_group=pricing_group,
            begins=begins,
        )
        for reservation_unit in reservation_units
    ])
    return pricing_group


def _move_sports_round_to_shared_pricing_group(*, tax_level: TaxLevel, sales_item: SalesItem) -> None:
    """
    Make a shared pricing group with two price options for the reservation units of the sports application round,
    and move the reservation units from their own pricing groups to it.
    """
    reservation_units = list(
        ReservationUnit.objects
        .filter(application_rounds__application_form=ApplicationFormType.SPORTS_FORM)
        .select_related("unit")
        .distinct()
        .order_by("pk")
    )
    if not reservation_units:
        return

    first_unit = reservation_units[0].unit
    unit_group = first_unit.unit_groups.order_by("pk").first()
    if unit_group is None:
        return

    own_rows = ReservationUnitPricingGroup.objects.filter(reservation_unit__in=reservation_units)
    own_pricing_group_pks = list(own_rows.values_list("pricing_group", flat=True))
    begins = min(own_rows.values_list("begins", flat=True))

    own_rows.delete()
    PricingGroup.objects.filter(pk__in=own_pricing_group_pks).delete()

    price_options = _get_or_create_age_price_options(unit_group=unit_group)

    pricing_group = PricingGroup.objects.create(
        name="Liikunta, kausivaraukset",
        name_fi="Liikunta, kausivaraukset",
        name_en="Sports, seasonal bookings",
        name_sv="Idrott, säsongsbokningar",
        unit_group=unit_group,
    )

    PriceComponent.objects.bulk_create([
        PriceComponent(
            pricing_group=pricing_group,
            kind=PriceComponentKind.BASE,
            valid_from=begins,
            valid_until=None,
            price_option=price_options.adults,
            amount=Decimal(15),
            price_unit=PriceUnit.PER_HOUR,
            tax_level=tax_level,
            sales_item=sales_item,
        ),
        PriceComponent(
            pricing_group=pricing_group,
            kind=PriceComponentKind.BASE,
            valid_from=begins,
            valid_until=None,
            price_option=price_options.juniors,
            amount=Decimal(8),
            price_unit=PriceUnit.PER_HOUR,
            tax_level=tax_level,
            sales_item=sales_item,
            can_apply_for_discount=True,
        ),
    ])

    ReservationUnitPricingGroup.objects.bulk_create([
        ReservationUnitPricingGroup(
            reservation_unit=reservation_unit,
            pricing_group=pricing_group,
            begins=begins,
        )
        for reservation_unit in reservation_units
    ])


def _create_unused_shared_pricing_group(*, tax_level: TaxLevel, sales_item: SalesItem) -> None:
    """
    Make a shared pricing group in the pricing unit group that no reservation unit uses,
    so that the pricing configurator has a group to move a reservation unit to.
    """
    unit_group = UnitGroup.objects.used_for_pricing().first()
    if unit_group is None:
        return

    price_options = _get_or_create_age_price_options(unit_group=unit_group)

    pricing_group = PricingGroup.objects.create(
        name="Liikunta, hintaryhmä 2",
        name_fi="Liikunta, hintaryhmä 2",
        name_en="Sports, price category 2",
        name_sv="Idrott, priskategori 2",
        unit_group=unit_group,
    )

    begins = local_date()
    PriceComponent.objects.bulk_create([
        PriceComponent(
            pricing_group=pricing_group,
            kind=PriceComponentKind.BASE,
            valid_from=begins,
            valid_until=None,
            price_option=price_options.adults,
            amount=Decimal(30),
            price_unit=PriceUnit.PER_HOUR,
            tax_level=tax_level,
            sales_item=sales_item,
        ),
        PriceComponent(
            pricing_group=pricing_group,
            kind=PriceComponentKind.BASE,
            valid_from=begins,
            valid_until=None,
            price_option=price_options.juniors,
            amount=Decimal(15),
            price_unit=PriceUnit.PER_HOUR,
            tax_level=tax_level,
            sales_item=sales_item,
            can_apply_for_discount=True,
        ),
    ])


class AgePriceOptions(NamedTuple):
    adults: PriceOption
    juniors: PriceOption


def _get_or_create_age_price_options(*, unit_group: UnitGroup) -> AgePriceOptions:
    adults, _ = PriceOption.objects.get_or_create(
        unit_group=unit_group,
        name="Aikuiset",
        defaults={
            "name_fi": "Aikuiset",
            "name_en": "Adults",
            "name_sv": "Vuxna",
            "description": "Yli 20-vuotiaat",
            "description_fi": "Yli 20-vuotiaat",
            "description_en": "Over 20 years old",
            "description_sv": "Över 20 år",
        },
    )

    juniors, _ = PriceOption.objects.get_or_create(
        unit_group=unit_group,
        name="Juniorit",
        defaults={
            "name_fi": "Juniorit",
            "name_en": "Juniors",
            "name_sv": "Juniorer",
            "description": "Alle 20-vuotiaat",
            "description_fi": "Alle 20-vuotiaat",
            "description_en": "Under 20 years old",
            "description_sv": "Under 20 år",
        },
    )

    return AgePriceOptions(adults=adults, juniors=juniors)


def _move_from_shared_pricing_group_to_own_prices(
    *,
    pricing_group: PricingGroup,
    tax_level: TaxLevel,
    sales_item: SalesItem,
) -> None:
    """
    Give one reservation unit of the shared pricing group its own prices from a future date,
    so that the pricing configurator has a move from a shared group to own prices to show.
    The own prices use the sales item of the shared group, so the payment product of the reservation unit still matches.
    """
    reservation_unit = (
        ReservationUnit.objects
        .filter(reservation_unit_pricing_groups__pricing_group=pricing_group)
        # Own prices have no price options, so an application round would lose its options.
        .exclude(application_rounds__isnull=False)
        .order_by("pk")
        .first()
    )
    if reservation_unit is None:
        return

    own_pricing_group = PricingGroup.objects.create(
        name=reservation_unit.name,
        name_fi=reservation_unit.name_fi,
        name_en=reservation_unit.name_en,
        name_sv=reservation_unit.name_sv,
        unit_group=None,
    )

    begins = local_date() + datetime.timedelta(days=90)
    PriceComponent.objects.create(
        pricing_group=own_pricing_group,
        kind=PriceComponentKind.BASE,
        valid_from=begins,
        valid_until=None,
        price_option=None,
        amount=Decimal(18),
        price_unit=PriceUnit.PER_HOUR,
        tax_level=tax_level,
        sales_item=sales_item,
    )

    ReservationUnitPricingGroup.objects.create(
        reservation_unit=reservation_unit,
        pricing_group=own_pricing_group,
        begins=begins,
    )


def _schedule_shared_pricing_group(*, pricing_group: PricingGroup) -> None:
    """
    Move one reservation unit of the unit group of the shared pricing group from its own pricing group
    to the shared group in the future, so that the pricing configurator has a scheduled change to show.
    The reservation unit allows reservations of up to 8 hours, like the other reservation units of the group.
    """
    reservation_unit = (
        ReservationUnit.objects
        .filter(
            unit__unit_groups=pricing_group.unit_group,
            reservation_unit_pricing_groups__pricing_group__unit_group__isnull=True,
        )
        # The shared group has paid prices. A reservation unit that is paid online would need verkkokauppa products
        # for the sales items of the group, and one without a payment type could not be booked.
        .filter(payment_type=PaymentType.ON_SITE)
        .exclude(application_rounds__isnull=False)
        .order_by("pk")
        .first()
    )
    if reservation_unit is None:
        return

    reservation_unit.max_reservation_duration = datetime.timedelta(hours=8)
    reservation_unit.save(update_fields=["max_reservation_duration"])

    ReservationUnitPricingGroup.objects.create(
        reservation_unit=reservation_unit,
        pricing_group=pricing_group,
        begins=local_date() + datetime.timedelta(days=30),
    )
