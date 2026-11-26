from __future__ import annotations

import datetime
import uuid
from typing import TYPE_CHECKING, Any, ClassVar

from django.conf import settings
from django.contrib.postgres.fields import ArrayField
from django.contrib.postgres.search import SearchVectorField
from django.db import models
from django.db.models import Subquery
from django.db.models.functions import Coalesce, TruncDate
from django.utils.translation import gettext_lazy as _
from django_nh3.models import Nh3CharField
from lazy_managers import LazyModelAttribute, LazyModelManager
from lookup_property import L, lookup_property

from tilavarauspalvelu.enums import (
    AccessType,
    AuthenticationType,
    PaymentType,
    PriceComponentKind,
    ReservationFormType,
    ReservationKind,
    ReservationStartInterval,
    ReservationUnitPublishingState,
    ReservationUnitReservationState,
    TermsOfUseTypeChoices,
)
from utils.auditlog_util import AuditLogger
from utils.date_utils import DEFAULT_TIMEZONE, local_date
from utils.db import Now
from utils.fields.model import TextChoicesField

if TYPE_CHECKING:
    from decimal import Decimal

    from lazy_managers import LazyAttribute

    from tilavarauspalvelu.models import (
        ApplicationRound,
        ApplicationRoundTimeSlot,
        Equipment,
        IntendedUse,
        PaymentProduct,
        Reservation,
        ReservationSeries,
        ReservationUnitAccessType,
        ReservationUnitHierarchy,
        ReservationUnitImage,
        ReservationUnitOption,
        ReservationUnitPricing,
        ReservationUnitPricingGroup,
        Resource,
        Space,
    )
    from tilavarauspalvelu.models._base import ManyToManyRelatedManager, OneToManyRelatedManager
    from tilavarauspalvelu.models.application_round.queryset import ApplicationRoundQuerySet
    from tilavarauspalvelu.models.application_round_time_slot.queryset import ApplicationRoundTimeSlotQuerySet
    from tilavarauspalvelu.models.equipment.queryset import EquipmentQuerySet
    from tilavarauspalvelu.models.intended_use.queryset import IntendedUseQuerySet
    from tilavarauspalvelu.models.payment_product.queryset import PaymentProductQuerySet
    from tilavarauspalvelu.models.reservation.queryset import ReservationQuerySet
    from tilavarauspalvelu.models.reservation_series.queryset import ReservationSeriesQuerySet
    from tilavarauspalvelu.models.reservation_unit_access_type.queryset import ReservationUnitAccessTypeQuerySet
    from tilavarauspalvelu.models.reservation_unit_image.queryset import ReservationUnitImageQuerySet
    from tilavarauspalvelu.models.reservation_unit_option.queryset import ReservationUnitOptionQuerySet
    from tilavarauspalvelu.models.reservation_unit_pricing.queryset import ReservationUnitPricingQuerySet
    from tilavarauspalvelu.models.reservation_unit_pricing_group.queryset import ReservationUnitPricingGroupQuerySet
    from tilavarauspalvelu.models.resource.queryset import ResourceQuerySet
    from tilavarauspalvelu.models.space.queryset import SpaceQuerySet

    from .actions import ReservationUnitActions
    from .queryset import ReservationUnitManager
    from .validators import ReservationUnitValidator


__all__ = [
    "ReservationUnit",
]


class ReservationUnit(models.Model):
    # IDs

    ext_uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)  # ID for external systems
    rank = models.PositiveIntegerField(default=0, db_index=True)  # Used for ordering

    # Strings

    name = models.CharField(max_length=255)
    description = Nh3CharField(
        blank=True,
        default="",
        max_length=8000,  # Double of the limit of 4000 chars in order to accommodate HTML tags
    )
    contact_information = Nh3CharField(
        blank=True,
        default="",
        max_length=1000,  # Double of the limit of 500 chars in order to accommodate HTML tags
    )
    notes_when_applying = Nh3CharField(
        null=True,
        blank=True,
        max_length=4000,  # Double of the limit of 2000 chars in order to accommodate HTML tags
    )
    reservation_pending_instructions = Nh3CharField(
        blank=True,
        default="",
        max_length=8000,  # Double of the limit of 8000 chars in order to accommodate HTML tags
    )
    reservation_confirmed_instructions = Nh3CharField(
        blank=True,
        default="",
        max_length=8000,  # Double of the limit of 8000 chars in order to accommodate HTML tags
    )
    reservation_cancelled_instructions = Nh3CharField(
        blank=True,
        default="",
        max_length=8000,  # Double of the limit of 8000 chars in order to accommodate HTML tags
    )

    # Integers

    surface_area = models.IntegerField(null=True, blank=True)
    min_persons = models.PositiveIntegerField(null=True, blank=True)
    max_persons = models.PositiveIntegerField(null=True, blank=True)
    max_reservations_per_user = models.PositiveIntegerField(null=True, blank=True)
    # In calculations this is interpreted as the beginning of the calculated day.
    # e.g. Today is 2023-10-10
    # min_days_before = 1, earliest reservation that can be made is 2023-10-11 00:00
    # min_days_before = 2, earliest reservation that can be made is 2023-10-12 00:00
    reservations_min_days_before = models.PositiveIntegerField(null=True, blank=True)
    # The latest reservation that can be made is calculated as now + max_days_before. No time interpretation made.
    reservations_max_days_before = models.PositiveIntegerField(null=True, blank=True)

    # Datetime

    reservation_begins_at = models.DateTimeField(null=True, blank=True, db_index=True)
    reservation_ends_at = models.DateTimeField(null=True, blank=True, db_index=True)
    publish_begins_at = models.DateTimeField(null=True, blank=True, db_index=True)
    publish_ends_at = models.DateTimeField(null=True, blank=True, db_index=True)
    min_reservation_duration = models.DurationField(null=True, blank=True)
    max_reservation_duration = models.DurationField(null=True, blank=True)
    buffer_time_before = models.DurationField(default=datetime.timedelta(), blank=True)
    buffer_time_after = models.DurationField(default=datetime.timedelta(), blank=True)
    updated_at = models.DateTimeField(auto_now=True, db_index=True)

    # Booleans

    is_draft = models.BooleanField(default=False, blank=True, db_index=True)
    is_archived = models.BooleanField(default=False, db_index=True)
    require_adult_reservee = models.BooleanField(default=False, blank=True)
    require_reservation_handling = models.BooleanField(default=False, blank=True)
    reservation_block_whole_day = models.BooleanField(default=False, blank=True)
    can_apply_free_of_charge = models.BooleanField(default=False, blank=True)

    # Enums

    authentication = TextChoicesField(
        enum=AuthenticationType,
        default=AuthenticationType.WEAK,
    )
    reservation_start_interval = TextChoicesField(
        enum=ReservationStartInterval,
        default=ReservationStartInterval.INTERVAL_15_MINUTES,
    )
    reservation_kind = TextChoicesField(
        enum=ReservationKind,
        default=ReservationKind.DIRECT_AND_SEASON,
        db_index=True,
    )
    reservation_form = TextChoicesField(
        enum=ReservationFormType,
        default=ReservationFormType.CONTACT_INFO_FORM,
        db_index=True,
    )
    # The payment type is separate from the pricing, because prices and payment types change independently.
    payment_type = TextChoicesField(enum=PaymentType, null=True, blank=True)

    # List fields

    search_terms = ArrayField(models.CharField(max_length=255), blank=True, default=list)

    # Many-to-One related

    unit = models.ForeignKey(
        "tilavarauspalvelu.Unit",
        related_name="reservation_units",
        on_delete=models.PROTECT,
    )
    origin_hauki_resource = models.ForeignKey(
        "tilavarauspalvelu.OriginHaukiResource",
        related_name="reservation_units",
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
    )
    reservation_unit_type = models.ForeignKey(
        "tilavarauspalvelu.ReservationUnitType",
        related_name="reservation_units",
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
    )
    cancellation_rule = models.ForeignKey(
        "tilavarauspalvelu.ReservationUnitCancellationRule",
        related_name="reservation_units",
        on_delete=models.PROTECT,
        blank=True,
        null=True,
    )
    cancellation_terms = models.ForeignKey(
        "tilavarauspalvelu.TermsOfUse",
        related_name="cancellation_terms_reservation_units",
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        limit_choices_to=models.Q(terms_type=TermsOfUseTypeChoices.CANCELLATION),
    )
    service_specific_terms = models.ForeignKey(
        "tilavarauspalvelu.TermsOfUse",
        related_name="service_specific_terms_reservation_units",
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        limit_choices_to=models.Q(terms_type=TermsOfUseTypeChoices.SERVICE),
    )
    pricing_terms = models.ForeignKey(
        "tilavarauspalvelu.TermsOfUse",
        related_name="pricing_terms_reservation_units",
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        limit_choices_to=models.Q(terms_type=TermsOfUseTypeChoices.PRICING),
    )
    payment_terms = models.ForeignKey(
        "tilavarauspalvelu.TermsOfUse",
        related_name="payment_terms_reservation_units",
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        limit_choices_to=models.Q(terms_type=TermsOfUseTypeChoices.PAYMENT),
    )
    payment_merchant = models.ForeignKey(
        "tilavarauspalvelu.PaymentMerchant",
        related_name="reservation_units",
        on_delete=models.PROTECT,
        blank=True,
        null=True,
    )
    payment_accounting = models.ForeignKey(
        "tilavarauspalvelu.PaymentAccounting",
        related_name="reservation_units",
        on_delete=models.PROTECT,
        blank=True,
        null=True,
    )

    # Many-to-Many related

    spaces: ManyToManyRelatedManager[Space, SpaceQuerySet] = models.ManyToManyField(  # type: ignore[assignment]
        "tilavarauspalvelu.Space",
        related_name="reservation_units",
        blank=True,
    )
    resources: ManyToManyRelatedManager[Resource, ResourceQuerySet] = models.ManyToManyField(  # type: ignore[assignment]
        "tilavarauspalvelu.Resource",
        related_name="reservation_units",
        blank=True,
    )
    intended_uses: ManyToManyRelatedManager[IntendedUse, IntendedUseQuerySet] = models.ManyToManyField(  # type: ignore[assignment]
        "tilavarauspalvelu.IntendedUse",
        related_name="reservation_units",
        blank=True,
    )
    equipments: ManyToManyRelatedManager[Equipment, EquipmentQuerySet] = models.ManyToManyField(  # type: ignore[assignment]
        "tilavarauspalvelu.Equipment",
        related_name="reservation_units",
        blank=True,
    )

    # Pre-calculated search vectors.

    search_vector_fi = SearchVectorField(blank=True, default="")
    search_vector_en = SearchVectorField(blank=True, default="")
    search_vector_sv = SearchVectorField(blank=True, default="")

    # Translated field hints
    name_fi: str | None
    name_sv: str | None
    name_en: str | None
    description_fi: str | None
    description_sv: str | None
    description_en: str | None
    notes_when_applying_fi: str | None
    notes_when_applying_sv: str | None
    notes_when_applying_en: str | None
    reservation_pending_instructions_fi: str | None
    reservation_pending_instructions_sv: str | None
    reservation_pending_instructions_en: str | None
    reservation_confirmed_instructions_fi: str | None
    reservation_confirmed_instructions_sv: str | None
    reservation_confirmed_instructions_en: str | None
    reservation_cancelled_instructions_fi: str | None
    reservation_cancelled_instructions_sv: str | None
    reservation_cancelled_instructions_en: str | None

    objects: ClassVar[ReservationUnitManager] = LazyModelManager.new()
    # modeltranslation replaces `ReservationUnitManager` at runtime, so the mypy plugin cannot find its type.
    _default_manager: ClassVar[ReservationUnitManager]
    actions: LazyAttribute[ReservationUnitActions] = LazyModelAttribute.new()
    validators: LazyAttribute[ReservationUnitValidator] = LazyModelAttribute.new()

    # Not stored in the database. The GraphQL save sets it when the Hauki export fails,
    # so that the mutation output can tell the staff UI to show a warning.
    hauki_export_failed: bool = False

    reservation_unit_hierarchy: ReservationUnitHierarchy
    """
    Can be missing. Reading a missing value raises 'ReservationUnitHierarchy.DoesNotExist'.
    Check with 'hasattr' first.
    """

    pricings: OneToManyRelatedManager[ReservationUnitPricing, ReservationUnitPricingQuerySet]
    reservation_unit_pricing_groups: OneToManyRelatedManager[
        ReservationUnitPricingGroup, ReservationUnitPricingGroupQuerySet
    ]
    reservation_unit_options: OneToManyRelatedManager[ReservationUnitOption, ReservationUnitOptionQuerySet]
    images: OneToManyRelatedManager[ReservationUnitImage, ReservationUnitImageQuerySet]
    access_types: OneToManyRelatedManager[ReservationUnitAccessType, ReservationUnitAccessTypeQuerySet]
    reservation_series: OneToManyRelatedManager[ReservationSeries, ReservationSeriesQuerySet]
    reservations: OneToManyRelatedManager[Reservation, ReservationQuerySet]
    payment_products: OneToManyRelatedManager[PaymentProduct, PaymentProductQuerySet]
    application_round_time_slots: OneToManyRelatedManager[ApplicationRoundTimeSlot, ApplicationRoundTimeSlotQuerySet]
    application_rounds: ManyToManyRelatedManager[ApplicationRound, ApplicationRoundQuerySet]

    # Set only by 'ReservationUnitNode.optimize_reservable_time_spans'. The datetimes are ISO 8601 strings.
    reservable_time_spans_in_period: list[dict[str, str]]
    # Set only by 'ReservationUnitNode.optimize_price_summary'.
    price_summary_components: list[dict[str, Any]]
    price_summary_date: datetime.date
    # Set only by 'ReservationUnitNode.optimize_next_price_change'.
    scheduled_pricing_groups: list[dict[str, Any]]

    class Meta:
        db_table = "reservation_unit"
        base_manager_name = "objects"
        verbose_name = _("reservation unit")
        verbose_name_plural = _("reservation units")
        ordering = ["rank", "id"]

    def __str__(self) -> str:
        return f"{self.name}, {getattr(self.unit, 'name', '')}"

    @lookup_property
    def highest_price_today() -> Decimal | None:
        """
        The highest base or surcharge amount that is in effect today.
        None if the reservation unit has no price today.
        A value above zero means that the reservation unit has a paid price today.
        """
        from tilavarauspalvelu.models import PriceComponent, ReservationUnitPricingGroup

        # Lookup properties build this expression once per process, so the date must come from the database.
        today = TruncDate(Now(), tzinfo=DEFAULT_TIMEZONE)

        active_pricing_group = models.Subquery(
            queryset=(
                ReservationUnitPricingGroup.objects
                .filter(reservation_unit=models.OuterRef(models.OuterRef("pk")), begins__lte=today)
                .order_by("-begins")
                .values("pricing_group")[:1]
            ),
        )
        return models.Subquery(  # type: ignore[return-value]
            queryset=(
                PriceComponent.objects
                .filter(
                    models.Q(valid_until__isnull=True) | models.Q(valid_until__gt=today),
                    pricing_group=active_pricing_group,
                    kind__in=[PriceComponentKind.BASE, PriceComponentKind.SURCHARGE],
                    valid_from__lte=today,
                )
                .order_by("-amount")
                .values("amount")[:1]
            ),
            output_field=models.DecimalField(max_digits=10, decimal_places=2, null=True),
        )

    @highest_price_today.override
    def _(self) -> Decimal | None:
        from tilavarauspalvelu.models import PriceComponent

        today = local_date()
        pricing_group_row = self.reservation_unit_pricing_groups.filter(begins__lte=today).order_by("-begins").first()
        if pricing_group_row is None:
            return None

        components = PriceComponent.objects.filter(
            models.Q(valid_until__isnull=True) | models.Q(valid_until__gt=today),
            pricing_group=pricing_group_row.pricing_group_id,
            kind__in=[PriceComponentKind.BASE, PriceComponentKind.SURCHARGE],
            valid_from__lte=today,
        )
        return components.order_by("-amount").values_list("amount", flat=True).first()

    @lookup_property
    def publishing_state() -> ReservationUnitPublishingState:
        """State indicating the publishing status of the reservation unit."""
        case = models.Case(
            # Reservation Unit has been archived.
            models.When(
                models.Q(is_archived=True),
                then=models.Value(ReservationUnitPublishingState.ARCHIVED.value),
            ),
            # Reservation Unit is still a draft.
            models.When(
                models.Q(is_draft=True),
                then=models.Value(ReservationUnitPublishingState.DRAFT.value),
            ),
            # Reservation Unit is going to be published, but has not been set to unpublish in the future.
            models.When(
                (
                    # Publishes in the future.
                    models.Q(publish_begins_at__isnull=False)
                    & models.Q(publish_begins_at__gt=Now())
                    & (
                        # Does not unpublish.
                        models.Q(publish_ends_at__isnull=True)
                        # Was previously unpublished.
                        | models.Q(publish_ends_at__lte=Now())
                    )
                ),
                then=models.Value(ReservationUnitPublishingState.SCHEDULED_PUBLISHING.value),
            ),
            # Reservation Unit is currently unpublished and is not going to be published in the future.
            models.When(
                (
                    (
                        # Is unpublished.
                        models.Q(publish_ends_at__isnull=False)
                        & models.Q(publish_ends_at__lte=Now())
                        & (
                            # Was previously always published.
                            models.Q(publish_begins_at__isnull=True)
                            # Was previously published, but before it was unpublished.
                            | (
                                models.Q(publish_begins_at__lte=Now())  #
                                & models.Q(publish_begins_at__lte=models.F("publish_ends_at"))
                            )
                        )
                    )
                    | (
                        # Publishes and unpublishes at the exact same time.
                        models.Q(publish_begins_at__isnull=False)
                        & models.Q(publish_ends_at__isnull=False)
                        & models.Q(publish_begins_at=models.F("publish_ends_at"))
                    )
                ),
                then=models.Value(ReservationUnitPublishingState.HIDDEN.value),
            ),
            # Reservation Unit is currently published, but is going to unpublish in the future.
            # It might be set to become published again in the future, but after it first unpublishes.
            models.When(
                (
                    # Unpublishes in the future.
                    models.Q(publish_ends_at__isnull=False)
                    & models.Q(publish_ends_at__gt=Now())
                    & (
                        # Was always published.
                        models.Q(publish_begins_at__isnull=True)
                        # Was published in the past.
                        | models.Q(publish_begins_at__lte=Now())
                        # Publishing begins again in the future, but after it first unpublishes.
                        | models.Q(publish_begins_at__gt=models.F("publish_ends_at"))
                    )
                ),
                then=models.Value(ReservationUnitPublishingState.SCHEDULED_HIDING.value),
            ),
            # Reservation Unit has not been published, but is going to be published,
            # and then unpublished in the future.
            models.When(
                (
                    # Publishes in the future.
                    models.Q(publish_begins_at__isnull=False)
                    & models.Q(publish_begins_at__gt=Now())
                    # Unpublishes in the future.
                    & models.Q(publish_ends_at__isnull=False)
                    & models.Q(publish_ends_at__gt=Now())
                    # Publishes before it unpublishes.
                    & models.Q(publish_begins_at__lt=models.F("publish_ends_at"))
                ),
                then=models.Value(ReservationUnitPublishingState.SCHEDULED_PERIOD.value),
            ),
            # Otherwise, Reservation Unit is published.
            default=models.Value(ReservationUnitPublishingState.PUBLISHED.value),
            output_field=TextChoicesField(enum=ReservationUnitPublishingState),
        )
        return case  # type: ignore[return-value]  # noqa: RET504

    @lookup_property
    def reservation_state() -> ReservationUnitReservationState:
        case = models.Case(
            # Reservation Unit is currently not reservable, but will be in the future.
            models.When(
                (
                    # Reservation period begins in the future.
                    models.Q(reservation_begins_at__isnull=False)
                    & models.Q(reservation_begins_at__gt=Now())
                    & (
                        # No previous reservation period.
                        models.Q(reservation_ends_at__isnull=True)
                        # Previous reservation period ended in the past.
                        | models.Q(reservation_ends_at__lte=Now())
                    )
                ),
                then=models.Value(ReservationUnitReservationState.SCHEDULED_RESERVATION.value),
            ),
            # Reservation Unit is currently not reservable, but will be in the future for a specific period.
            models.When(
                (
                    # Reservation period begins in the future.
                    models.Q(reservation_begins_at__isnull=False)
                    & models.Q(reservation_begins_at__gt=Now())
                    # Reservation period ends in the future
                    & models.Q(reservation_ends_at__isnull=False)
                    & models.Q(reservation_ends_at__gt=Now())
                    # Reservation period begins before it ends.
                    & models.Q(reservation_begins_at__lt=models.F("reservation_ends_at"))
                ),
                then=models.Value(ReservationUnitReservationState.SCHEDULED_PERIOD.value),
            ),
            # Reservation Unit doesn't have a price today,
            #  OR it has a paid price paid in verkkokauppa with no payment product,
            #  OR it was reservable in the past (but not anymore),
            #  OR reservation period is zero-length.
            models.When(
                (
                    # No price today.
                    L(highest_price_today=None)
                    | (
                        # Paid price paid in verkkokauppa with no payment product.
                        L(highest_price_today__gt=0)
                        # The create mutation needs a product also when the payment type is empty.
                        & ~models.Q(payment_type=PaymentType.ON_SITE.value)
                        & L(has_payment_product=False)
                        # When using Mock Verkkokauppa API, pricing is valid even if there is no payment product.
                        if not settings.MOCK_VERKKOKAUPPA_API_ENABLED
                        else ~models.Q()  # Evaluates to False
                    )
                    | (
                        # Reservation period ended now or in the past.
                        models.Q(reservation_ends_at__isnull=False)
                        & models.Q(reservation_ends_at__lte=Now())
                        & (
                            # Reservation period was previously open.
                            models.Q(reservation_begins_at__isnull=True)
                            # Reservation period begun before it ended.
                            | (
                                models.Q(reservation_begins_at__isnull=False)
                                & models.Q(reservation_begins_at__lt=models.F("reservation_ends_at"))
                            )
                        )
                    )
                    | (
                        # Reservation period begins and ends at the exact same time.
                        models.Q(reservation_begins_at__isnull=False)
                        & models.Q(reservation_ends_at__isnull=False)
                        & models.Q(reservation_ends_at=models.F("reservation_begins_at"))
                    )
                ),
                then=models.Value(ReservationUnitReservationState.RESERVATION_CLOSED.value),
            ),
            # Reservation Unit is currently reservable, but will be closed in the future.
            # It might be set to become reservable again in the future, but after it first closes.
            models.When(
                (
                    # Reservation period ends in the future.
                    models.Q(reservation_ends_at__isnull=False)
                    & models.Q(reservation_ends_at__gt=Now())
                    & (
                        # Reservation period has never been closed.
                        models.Q(reservation_begins_at__isnull=True)
                        # Reservation period has begun in the past.
                        | models.Q(reservation_begins_at__lte=Now())
                        # Reservation period has begins again in the future, but after it first ends.
                        | models.Q(reservation_begins_at__gt=models.F("reservation_ends_at"))
                    )
                ),
                then=models.Value(ReservationUnitReservationState.SCHEDULED_CLOSING.value),
            ),
            # Otherwise, Reservation Unit is reservable
            default=models.Value(ReservationUnitReservationState.RESERVABLE.value),
            output_field=TextChoicesField(enum=ReservationUnitReservationState),
        )

        return case  # type: ignore[return-value]  # noqa: RET504

    @lookup_property
    def has_payment_product() -> bool:
        """Whether the reservation unit has a verkkokauppa product with a sales item for its current merchant."""
        from tilavarauspalvelu.models import PaymentProduct

        merchant = Coalesce(
            models.OuterRef("payment_merchant"),
            models.OuterRef("unit__payment_merchant"),
        )
        products = PaymentProduct.objects.filter(
            reservation_unit=models.OuterRef("pk"),
            sales_item__isnull=False,
            merchant=merchant,
        )
        return models.Exists(products)  # type: ignore[return-value]

    @has_payment_product.override
    def _(self) -> bool:
        merchant = self.actions.get_merchant()
        if merchant is None:
            return False
        return self.payment_products.filter(sales_item__isnull=False, merchant=merchant).exists()

    @lookup_property
    def current_access_type() -> AccessType | None:
        """The access type that is currently active for the reservation unit."""
        from tilavarauspalvelu.models import ReservationUnitAccessType

        sq = Subquery(
            queryset=(
                ReservationUnitAccessType.objects
                .filter(reservation_unit=models.OuterRef("pk"))
                .active()
                .values("access_type")[:1]
            ),
            output_field=TextChoicesField(enum=AccessType, null=True),
        )
        return sq  # type: ignore[return-value]  # noqa: RET504

    @current_access_type.override
    def _(self) -> AccessType | None:
        return self.access_types.active().values_list("access_type", flat=True).first()

    @lookup_property
    def is_visible() -> bool:
        return (
            (
                # Always visible
                models.Q(publish_begins_at__isnull=True)  # type: ignore[return-value]
                & models.Q(publish_ends_at__isnull=True)
            )
            | (
                # Visible until publish ends
                models.Q(publish_begins_at__isnull=True)  #
                & models.Q(publish_ends_at__isnull=False)
                & models.Q(publish_ends_at__gt=Now())
            )
            | (
                # Visible since publish begun
                models.Q(publish_begins_at__isnull=False)  #
                & models.Q(publish_ends_at__isnull=True)
                & models.Q(publish_begins_at__lte=Now())
            )
            | (
                models.Q(publish_begins_at__isnull=False)  #
                & models.Q(publish_ends_at__isnull=False)
                & (
                    (
                        # Visible since publish begins, until publish ends
                        models.Q(publish_begins_at__lte=Now())  #
                        & models.Q(publish_ends_at__gt=Now())
                    )
                    | (
                        # Visible until publish ends, and then again after publish begins
                        models.Q(publish_begins_at__gt=Now())
                        & models.Q(publish_ends_at__gt=Now())
                        & models.Q(publish_ends_at__lt=models.F("publish_begins_at"))
                    )
                    | (
                        # Was visible until publish ended, and now again since publish begun
                        models.Q(publish_begins_at__lte=Now())
                        & models.Q(publish_ends_at__lte=Now())
                        & models.Q(publish_ends_at__lt=models.F("publish_begins_at"))
                    )
                )
            )
        )


AuditLogger.register(
    ReservationUnit,
    # Exclude lookup properties, since they are calculated values.
    exclude_fields=[
        "_highest_price_today",
        "_publishing_state",
        "_reservation_state",
        "_current_access_type",
        "_is_visible",
    ],
)
