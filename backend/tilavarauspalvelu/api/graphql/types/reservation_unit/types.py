import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any, NamedTuple

import graphene
from django.contrib.postgres.expressions import ArraySubquery
from django.db import models
from django.db.models import Sum
from django.db.models.functions import Cast, JSONObject
from graphene_django_extensions import DjangoNode
from graphene_django_extensions.errors import GQLCodeError
from lookup_property import L
from query_optimizer import AnnotatedField, DjangoListField, ManuallyOptimizedField
from query_optimizer.optimizer import QueryOptimizer
from whenever import Instant

from tilavarauspalvelu.api.graphql.types.reservation.types import ReservationNode
from tilavarauspalvelu.enums import (
    AccessType,
    PaymentType,
    PriceComponentKind,
    PriceUnit,
    ReservationUnitPublishingState,
    ReservationUnitReservationState,
)
from tilavarauspalvelu.integrations.opening_hours.hauki_link_generator import generate_hauki_link
from tilavarauspalvelu.models import (
    OriginHaukiResource,
    PaymentMerchant,
    PriceComponent,
    ReservableTimeSpan,
    Reservation,
    ReservationUnit,
    ReservationUnitPricingGroup,
    TaxLevelRate,
    Unit,
)
from tilavarauspalvelu.services.pricing.next_price_change import (
    ScheduledBasePrice,
    ScheduledPricingGroup,
    ScheduledSurcharge,
    find_next_price_change,
)
from tilavarauspalvelu.services.pricing.price_summary import BasePrice, Surcharge, summarize_prices
from tilavarauspalvelu.typing import AnyUser, error_codes
from utils.date_utils import DEFAULT_TIMEZONE, local_date
from utils.db import SubqueryCount

from .filtersets import ReservationUnitAllFilterSet, ReservationUnitFilterSet
from .permissions import ReservationUnitAllPermission, ReservationUnitPermission

if TYPE_CHECKING:
    from tilavarauspalvelu.services.pricing.next_price_change import PriceChange
    from tilavarauspalvelu.services.pricing.price_summary import PriceSummary
    from tilavarauspalvelu.typing import GQLInfo

__all__ = [
    "ReservationUnitAllNode",
    "ReservationUnitNode",
]


class ReservableTimeSpanItem(NamedTuple):
    start_datetime: datetime.datetime
    end_datetime: datetime.datetime


class ReservableTimeSpanType(graphene.ObjectType):
    start_datetime = graphene.DateTime(required=True)
    end_datetime = graphene.DateTime(required=True)


class PriceSummaryType(graphene.ObjectType):
    is_free = graphene.Boolean(required=True)
    lowest_amount = graphene.Decimal(required=True)
    price_unit = graphene.Field(graphene.Enum.from_enum(PriceUnit), required=True)
    varies = graphene.Boolean(required=True)
    can_apply_for_discount = graphene.Boolean(required=True)
    material_price_description_fi = graphene.String(required=True)
    material_price_description_en = graphene.String(required=True)
    material_price_description_sv = graphene.String(required=True)
    tax_percentage = graphene.Decimal(
        description="Today's tax percentage of the cheapest base price. Null if its tax level has no rate today.",
    )

    def resolve_price_unit(root: PriceSummary, info: GQLInfo) -> str:
        return root.price_unit.value


class PriceChangeType(graphene.ObjectType):
    begins = graphene.Date(required=True)
    summary = graphene.Field(PriceSummaryType, required=True)


class ReservationUnitNode(DjangoNode[ReservationUnit, AnyUser]):
    publishing_state = AnnotatedField(
        graphene.Enum.from_enum(ReservationUnitPublishingState),
        expression=L("publishing_state"),
        required=True,
    )
    reservation_state = AnnotatedField(
        graphene.Enum.from_enum(ReservationUnitReservationState),
        expression=L("reservation_state"),
        required=True,
    )
    payment_type = graphene.Field(graphene.Enum.from_enum(PaymentType), required=False)

    is_closed = graphene.Boolean(required=True)
    first_reservable_datetime = graphene.DateTime()
    effective_access_type = graphene.Field(graphene.Enum.from_enum(AccessType))

    hauki_url = ManuallyOptimizedField(graphene.String)

    price_summary = ManuallyOptimizedField(
        PriceSummaryType,
        on_date=graphene.Date(description="The date of the prices. Today if not given."),
        description="Summary of the prices of the pricing group that the reservation unit uses on the date.",
    )
    next_price_change = ManuallyOptimizedField(
        PriceChangeType,
        description=(
            "The first future change to the price summary, on a date on which a reservation can still begin. "
            "Null if there is none."
        ),
    )

    reservable_time_spans = ManuallyOptimizedField(
        graphene.List(graphene.NonNull(ReservableTimeSpanType)),
        start_date=graphene.Date(required=True),
        end_date=graphene.Date(required=True),
    )

    reservations = DjangoListField(ReservationNode)

    num_active_user_reservations = ManuallyOptimizedField(graphene.Int, required=True)

    calculated_surface_area = AnnotatedField(graphene.Int, expression=Sum("surface_area"), required=True)

    current_access_type = AnnotatedField(graphene.Enum.from_enum(AccessType), expression=L("current_access_type"))

    class Meta:
        model = ReservationUnit
        fields = [
            #
            # IDs
            "pk",
            "ext_uuid",
            "rank",
            #
            # Strings
            "name",
            "description",
            "notes_when_applying",
            "contact_information",
            "reservation_pending_instructions",
            "reservation_confirmed_instructions",
            "reservation_cancelled_instructions",
            #
            # Integers
            "surface_area",
            "calculated_surface_area",
            "min_persons",
            "max_persons",
            "max_reservations_per_user",
            "reservations_min_days_before",
            "reservations_max_days_before",
            #
            # Datetime
            "reservation_begins_at",
            "reservation_ends_at",
            "publish_begins_at",
            "publish_ends_at",
            "min_reservation_duration",
            "max_reservation_duration",
            "buffer_time_before",
            "buffer_time_after",
            #
            # Booleans
            "is_draft",
            "is_archived",
            "require_adult_reservee",
            "require_reservation_handling",
            "reservation_block_whole_day",
            #
            # Enums
            "authentication",
            "reservation_start_interval",
            "reservation_kind",
            "reservation_form",
            "payment_type",
            "publishing_state",
            "reservation_state",
            "current_access_type",
            #
            # List fields
            "search_terms",
            #
            # Forward many-to-one related
            "unit",
            "reservation_unit_type",
            "cancellation_rule",
            "cancellation_terms",
            "service_specific_terms",
            "pricing_terms",
            "payment_terms",
            "payment_merchant",
            #
            # Forward many-to-many related
            "spaces",
            "resources",
            "intended_uses",
            "equipments",
            #
            # Reverse many-to-many related
            "application_rounds",
            "reservations",
            #
            # Reverse one-to-many related
            "images",
            "reservation_unit_pricing_groups",
            "access_types",
            "application_round_time_slots",
            #
            # "Special" fields
            "hauki_url",
            "reservable_time_spans",
            "is_closed",
            "first_reservable_datetime",
            "effective_access_type",
            "num_active_user_reservations",
            "price_summary",
            "next_price_change",
        ]
        restricted_fields = {
            "cancellation_rule": lambda user: user.is_authenticated,
            "payment_merchant": lambda user, reservation_unit: user.permissions.can_manage_unit(reservation_unit.unit),
            "hauki_url": lambda user, reservation_unit: user.permissions.can_manage_unit(reservation_unit.unit),
        }
        max_complexity = 30
        filterset_class = ReservationUnitFilterSet
        permission_classes = [ReservationUnitPermission]

    @classmethod
    def filter_queryset(cls, queryset: models.QuerySet, info: GQLInfo) -> models.QuerySet:
        # Allow fetching data for archived reservation units, through relations from ReservationNode
        # and ReservationSeriesNode. These hold historical data for archived reservation units.
        allowed_roots = {
            "ReservationNode",
            "ReservationNodeConnection",
            "ReservationSeriesNode",
            "ReservationSeriesNodeConnection",
        }
        if getattr(info.return_type, "name", None) in allowed_roots:
            return queryset
        # Archived reservation units should not be directly visible in the API
        return queryset.filter(is_archived=False)

    def resolve_is_closed(root: ReservationUnit, info: GQLInfo) -> bool:
        # 'is_closed' is annotated by ReservationUnitFilterSet
        if hasattr(root, "is_closed"):
            return root.is_closed

        msg = (
            "Unexpected error: 'isClosed' should have been calculated but wasn't. "
            "Did you forget to set `calculateFirstReservableTime:true`?"
        )
        raise GQLCodeError(msg, code=error_codes.RESERVATION_UNIT_FIRST_RESERVABLE_DATETIME_NOT_CALCULATED)

    def resolve_first_reservable_datetime(root: ReservationUnit, info: GQLInfo) -> datetime.datetime | None:
        # 'first_reservable_datetime' is annotated by ReservationUnitFilterSet
        if hasattr(root, "first_reservable_datetime"):
            return root.first_reservable_datetime

        msg = (
            "Unexpected error: 'firstReservableDatetime' should have been calculated but wasn't. "
            "Did you forget to set `calculateFirstReservableTime:true`?"
        )
        raise GQLCodeError(msg, code=error_codes.RESERVATION_UNIT_FIRST_RESERVABLE_DATETIME_NOT_CALCULATED)

    def resolve_effective_access_type(root: ReservationUnit, info: GQLInfo) -> datetime.datetime | None:
        # 'effective_access_type' is annotated by ReservationUnitFilterSet
        if hasattr(root, "effective_access_type"):
            return root.effective_access_type

        msg = (
            "Unexpected error: 'effectiveAccessType' should have been calculated but wasn't. "
            "Did you forget to set `calculateFirstReservableTime:true`?"
        )
        raise GQLCodeError(msg, code=error_codes.RESERVATION_UNIT_FIRST_RESERVABLE_DATETIME_NOT_CALCULATED)

    @staticmethod
    def optimize_payment_merchant(queryset: models.QuerySet, optimizer: QueryOptimizer) -> models.QuerySet:
        # Fetch `payment_merchant` if not fetched yet.
        optimizer.get_or_set_child_optimizer(
            name="payment_merchant",
            optimizer=QueryOptimizer(
                PaymentMerchant,
                optimizer.info,
                name="payment_merchant",
                parent=optimizer,
            ),
        )

        # Fetch `unit` and unit's `payment_merchant` if not fetched yet.
        unit_optimizer = optimizer.get_or_set_child_optimizer(
            name="unit",
            optimizer=QueryOptimizer(
                Unit,
                optimizer.info,
                name="unit",
                parent=optimizer,
            ),
        )
        unit_optimizer.get_or_set_child_optimizer(
            name="payment_merchant",
            optimizer=QueryOptimizer(
                PaymentMerchant,
                optimizer.info,
                name="payment_merchant",
                parent=unit_optimizer,
            ),
        )

        return queryset

    def resolve_payment_merchant(root: ReservationUnit, info: GQLInfo) -> PaymentMerchant | None:
        if root.payment_merchant is not None:
            return root.payment_merchant
        if root.unit is not None and root.unit.payment_merchant is not None:
            return root.unit.payment_merchant
        return None

    @staticmethod
    def optimize_hauki_url(queryset: models.QuerySet, optimizer: QueryOptimizer) -> models.QuerySet:
        # Fetch `uuid` if not fetched yet.
        optimizer.only_fields.append("ext_uuid")

        # Fetch `origin_hauki_resource` if not fetched yet.
        optimizer.get_or_set_child_optimizer(
            name="origin_hauki_resource",
            optimizer=QueryOptimizer(
                OriginHaukiResource,
                optimizer.info,
                name="origin_hauki_resource",
                parent=optimizer,
            ),
        )
        optimizer.related_fields.append("origin_hauki_resource_id")

        # Fetch `unit` and `tprek_department_id` if not fetched yet.
        unit_optimizer = optimizer.get_or_set_child_optimizer(
            name="unit",
            optimizer=QueryOptimizer(
                Unit,
                optimizer.info,
                name="unit",
                parent=optimizer,
            ),
        )
        optimizer.related_fields.append("unit_id")
        unit_optimizer.only_fields.append("tprek_department_id")

        return queryset

    def resolve_hauki_url(root: ReservationUnit, info: GQLInfo) -> str | None:
        if root.origin_hauki_resource is None:
            return None

        if info.context.user.is_anonymous:
            return None

        return generate_hauki_link(
            reservation_unit_uuid=root.ext_uuid,
            user_email=info.context.user.email,
            organization_id=root.unit.hauki_department_id,
        )

    @staticmethod
    def optimize_reservable_time_spans(
        queryset: models.QuerySet,
        optimizer: QueryOptimizer,
        start_date: datetime.date,
        end_date: datetime.date,
    ) -> models.QuerySet:
        optimizer.related_fields.append("origin_hauki_resource_id")

        optimizer.annotations["reservable_time_spans_in_period"] = ArraySubquery(
            queryset=(
                ReservableTimeSpan.objects
                .filter(resource=models.OuterRef("origin_hauki_resource"))
                .overlapping_with_period(start=start_date, end=end_date)
                .annotate(
                    data=JSONObject(
                        start_datetime=models.F("start_datetime"),
                        end_datetime=models.F("end_datetime"),
                    ),
                )
                .values("data")
            ),
        )

        return queryset

    def resolve_reservable_time_spans(
        root: ReservationUnit,
        info: GQLInfo,
        **kwargs: Any,
    ) -> list[ReservableTimeSpanItem] | None:
        if root.origin_hauki_resource_id is None:
            return None

        # `optimize_reservable_time_spans` filters the time spans by the field arguments.
        # The annotation is JSON, so the datetimes are ISO 8601 strings.
        items: list[ReservableTimeSpanItem] = []
        for time_span in root.reservable_time_spans_in_period:
            start_datetime = datetime.datetime.fromisoformat(time_span["start_datetime"])
            end_datetime = datetime.datetime.fromisoformat(time_span["end_datetime"])
            item = ReservableTimeSpanItem(
                start_datetime=start_datetime.astimezone(DEFAULT_TIMEZONE),
                end_datetime=end_datetime.astimezone(DEFAULT_TIMEZONE),
            )
            items.append(item)

        return items

    @staticmethod
    def optimize_price_summary(
        queryset: models.QuerySet,
        optimizer: QueryOptimizer,
        on_date: datetime.date | None = None,
    ) -> models.QuerySet:
        price_date = on_date if on_date is not None else local_date()
        # A queryset annotation is lost when the reservation unit comes through a foreign key. This one is not.
        optimizer.annotations["price_summary_components"] = _component_data_on_date(price_date=price_date)
        optimizer.annotations["price_summary_date"] = models.Value(price_date, output_field=models.DateField())
        return queryset

    def resolve_price_summary(
        root: ReservationUnit,
        info: GQLInfo,
        on_date: datetime.date | None = None,
    ) -> PriceSummary | None:
        requested_date = on_date if on_date is not None else local_date()
        components: list[dict[str, Any]] = root.price_summary_components

        # The optimizer reads the field arguments by the field name, not by the alias.
        # So an aliased field can get the components of another date. Load them again for this reservation unit.
        if root.price_summary_date != requested_date:
            reservation_units = ReservationUnit.objects.filter(pk=root.pk).annotate(
                components=_component_data_on_date(price_date=requested_date),
            )
            components = reservation_units.values_list("components", flat=True).get()

        base_components = [component for component in components if component["kind"] == PriceComponentKind.BASE]
        base_prices = [
            BasePrice(
                amount=Decimal(component["amount"]),
                price_unit=PriceUnit(component["price_unit"]),
                can_apply_for_discount=component["can_apply_for_discount"],
                material_price_description_fi=component["material_price_description_fi"] or "",
                material_price_description_en=component["material_price_description_en"] or "",
                material_price_description_sv=component["material_price_description_sv"] or "",
                tax_percentage=(
                    Decimal(component["tax_percentage"]) if component["tax_percentage"] is not None else None
                ),
            )
            for component in base_components
        ]
        surcharges = [
            Surcharge(
                amount=Decimal(component["amount"]),
                can_apply_for_discount=component["can_apply_for_discount"],
            )
            for component in components
            if component["kind"] == PriceComponentKind.SURCHARGE
        ]
        return summarize_prices(base_prices=base_prices, surcharges=surcharges)

    @staticmethod
    def optimize_next_price_change(queryset: models.QuerySet, optimizer: QueryOptimizer) -> models.QuerySet:
        optimizer.annotations["scheduled_pricing_groups"] = _scheduled_pricing_group_data()
        optimizer.only_fields.append("reservation_ends_at")
        optimizer.only_fields.append("reservations_max_days_before")
        return queryset

    def resolve_next_price_change(root: ReservationUnit, info: GQLInfo) -> PriceChange | None:
        pricing_groups: list[ScheduledPricingGroup] = []
        for pricing_group in root.scheduled_pricing_groups:
            scheduled_prices = [
                ScheduledBasePrice(
                    base_price=BasePrice(
                        amount=Decimal(component["amount"]),
                        price_unit=PriceUnit(component["price_unit"]),
                        can_apply_for_discount=component["can_apply_for_discount"],
                        material_price_description_fi=component["material_price_description_fi"] or "",
                        material_price_description_en=component["material_price_description_en"] or "",
                        material_price_description_sv=component["material_price_description_sv"] or "",
                        tax_percentage=(
                            Decimal(component["tax_percentage"]) if component["tax_percentage"] is not None else None
                        ),
                    ),
                    valid_from=datetime.date.fromisoformat(component["valid_from"]),
                    valid_until=(
                        datetime.date.fromisoformat(component["valid_until"])
                        if component["valid_until"] is not None
                        else None
                    ),
                )
                for component in pricing_group["components"]
                if component["kind"] == PriceComponentKind.BASE
            ]
            scheduled_surcharges = [
                ScheduledSurcharge(
                    surcharge=Surcharge(
                        amount=Decimal(component["amount"]),
                        can_apply_for_discount=component["can_apply_for_discount"],
                    ),
                    valid_from=datetime.date.fromisoformat(component["valid_from"]),
                    valid_until=(
                        datetime.date.fromisoformat(component["valid_until"])
                        if component["valid_until"] is not None
                        else None
                    ),
                )
                for component in pricing_group["components"]
                if component["kind"] == PriceComponentKind.SURCHARGE
            ]
            scheduled_pricing_group = ScheduledPricingGroup(
                begins=datetime.date.fromisoformat(pricing_group["begins"]),
                base_prices=scheduled_prices,
                surcharges=scheduled_surcharges,
            )
            pricing_groups.append(scheduled_pricing_group)

        reservation_ends_at = Instant(root.reservation_ends_at) if root.reservation_ends_at is not None else None
        return find_next_price_change(
            pricing_groups=pricing_groups,
            reservation_ends_at=reservation_ends_at,
            reservations_max_days_before=root.reservations_max_days_before,
        )

    @staticmethod
    def optimize_num_active_user_reservations(queryset: models.QuerySet, optimizer: QueryOptimizer) -> models.QuerySet:
        if optimizer.info.context.user.is_anonymous:
            optimizer.annotations["num_active_user_reservations"] = models.Value(0)
            return queryset

        optimizer.annotations["num_active_user_reservations"] = SubqueryCount(
            Reservation.objects.filter_for_user_num_active_reservations(
                reservation_unit=models.OuterRef("id"),
                user=optimizer.info.context.user,
            ).values("id")
        )
        return queryset

    def resolve_num_active_user_reservations(root: ReservationUnit, info: GQLInfo) -> int:
        """
        Number of active reservations made by the user to this ReservationUnit.
        This is used to determine if the user can make a new reservation based on the max_reservations_per_user.
        """
        return getattr(root, "num_active_user_reservations", 0)


class ReservationUnitAllNode(DjangoNode[ReservationUnit, AnyUser]):
    """This Node should be kept to the bare minimum and never expose any relations to avoid performance issues."""

    class Meta:
        model = ReservationUnit
        fields = [
            "pk",
            "name",
        ]
        filterset_class = ReservationUnitAllFilterSet
        permission_classes = [ReservationUnitAllPermission]
        skip_registry = True

    @classmethod
    def filter_queryset(cls, queryset: models.QuerySet, info: GQLInfo) -> models.QuerySet:
        # Always hide archived reservation units
        return queryset.filter(is_archived=False)


# Internals


def _component_data_on_date(*, price_date: datetime.date) -> ArraySubquery:
    """
    Base and surcharge component data for the price summary of the reservation unit in the outer query,
    as it is on the given date.
    The tax percentage is the one of today, the same as in the price lines of a new reservation.
    """
    today = local_date()

    active_pricing_group = (
        ReservationUnitPricingGroup.objects
        .filter(reservation_unit=models.OuterRef(models.OuterRef("pk")), begins__lte=price_date)
        .order_by("-begins")
        .values("pricing_group")[:1]
    )
    tax_percentage_today = (
        TaxLevelRate.objects
        .filter(tax_level=models.OuterRef("tax_level"), begins__lte=today)
        .order_by("-begins")
        .values("percentage")[:1]
    )
    active_components = (
        PriceComponent.objects
        .filter(
            models.Q(valid_until__isnull=True) | models.Q(valid_until__gt=price_date),
            models.Q(price_option__isnull=True) | models.Q(price_option__is_active=True),
            pricing_group=models.Subquery(active_pricing_group),
            kind__in=[PriceComponentKind.BASE, PriceComponentKind.SURCHARGE],
            valid_from__lte=price_date,
        )
        .order_by("amount", "pk")
        .annotate(
            # Amounts as text, so that they do not go through a float in JSON.
            data=JSONObject(
                kind="kind",
                amount=Cast("amount", models.CharField()),
                price_unit="price_unit",
                can_apply_for_discount="can_apply_for_discount",
                material_price_description_fi="material_price_description_fi",
                material_price_description_en="material_price_description_en",
                material_price_description_sv="material_price_description_sv",
                tax_percentage=Cast(models.Subquery(tax_percentage_today), models.CharField()),
            ),
        )
        .values("data")
    )
    return ArraySubquery(active_components)


def _scheduled_pricing_group_data() -> ArraySubquery:
    """
    The pricing group that the reservation unit in the outer query uses today and the ones that begin later.
    Each with its base and surcharge components that are valid today or later.
    """
    today = local_date()

    active_begins = (
        ReservationUnitPricingGroup.objects
        .filter(reservation_unit=models.OuterRef("reservation_unit"), begins__lte=today)
        .order_by("-begins")
        .values("begins")[:1]
    )
    tax_percentage_today = (
        TaxLevelRate.objects
        .filter(tax_level=models.OuterRef("tax_level"), begins__lte=today)
        .order_by("-begins")
        .values("percentage")[:1]
    )
    components = (
        PriceComponent.objects
        .filter(
            models.Q(valid_until__isnull=True) | models.Q(valid_until__gt=today),
            models.Q(price_option__isnull=True) | models.Q(price_option__is_active=True),
            pricing_group=models.OuterRef("pricing_group"),
            kind__in=[PriceComponentKind.BASE, PriceComponentKind.SURCHARGE],
        )
        .order_by("amount", "pk")
        .annotate(
            # Amounts as text, so that they do not go through a float in JSON.
            data=JSONObject(
                kind="kind",
                amount=Cast("amount", models.CharField()),
                price_unit="price_unit",
                can_apply_for_discount="can_apply_for_discount",
                material_price_description_fi="material_price_description_fi",
                material_price_description_en="material_price_description_en",
                material_price_description_sv="material_price_description_sv",
                tax_percentage=Cast(models.Subquery(tax_percentage_today), models.CharField()),
                valid_from="valid_from",
                valid_until="valid_until",
            ),
        )
        .values("data")
    )
    pricing_groups = (
        ReservationUnitPricingGroup.objects
        .filter(
            models.Q(begins__gt=today) | models.Q(begins=models.Subquery(active_begins)),
            reservation_unit=models.OuterRef("pk"),
        )
        .order_by("begins")
        .annotate(data=JSONObject(begins="begins", components=ArraySubquery(components)))
        .values("data")
    )
    return ArraySubquery(pricing_groups)
