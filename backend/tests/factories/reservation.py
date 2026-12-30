import datetime
import math
import random
import uuid
from decimal import Decimal
from typing import TYPE_CHECKING, Any, Self

from factory import LazyAttribute, LazyFunction, fuzzy
from whenever import Instant

from tilavarauspalvelu.enums import (
    AccessType,
    MunicipalityChoice,
    OrderStatus,
    PaymentType,
    ReservationStateChoice,
    ReservationTypeChoice,
    ReserveeType,
)
from tilavarauspalvelu.models import Reservation
from utils.date_utils import local_datetime, local_start_of_day, next_hour, utc_datetime

from ._base import (
    FakerFI,
    ForeignKeyFactory,
    GenericDjangoModelFactory,
    ModelFactoryBuilder,
    ReverseForeignKeyFactory,
    ReverseOneToOneFactory,
)

if TYPE_CHECKING:
    from tilavarauspalvelu.models import ReservationUnit, User

__all__ = [
    "ReservationBuilder",
    "ReservationFactory",
]


class ReservationFactory(GenericDjangoModelFactory[Reservation]):
    class Meta:
        model = Reservation

    # Basic information
    name = FakerFI("word")
    description = FakerFI("sentence")
    num_persons = None
    state = ReservationStateChoice.CREATED
    type = ReservationTypeChoice.NORMAL
    handling_details = ""
    working_memo = ""

    cancel_reason = None
    cancel_details = ""

    # Time information
    begins_at = fuzzy.FuzzyDateTime(start_dt=utc_datetime(2021, 1, 1))
    ends_at = LazyAttribute(lambda i: i.begins_at + datetime.timedelta(hours=2))

    buffer_time_before = datetime.timedelta()
    buffer_time_after = datetime.timedelta()
    handled_at = None
    confirmed_at = None
    created_at = LazyFunction(local_datetime)

    # Access information
    access_type = AccessType.UNRESTRICTED.value
    access_code_generated_at = None
    access_code_is_active = False

    # Free of charge information
    applying_for_free_of_charge = False
    free_of_charge_reason = None

    # Reservee information
    reservee_identifier = FakerFI("company_business_id")
    reservee_first_name = FakerFI("first_name")
    reservee_last_name = FakerFI("last_name")
    reservee_email = FakerFI("ascii_email")
    reservee_phone = FakerFI("phone_number")
    reservee_organisation_name = FakerFI("company")
    reservee_address_zip = FakerFI("postcode")
    reservee_used_ad_login = False
    reservee_type = ReserveeType.INDIVIDUAL

    municipality = MunicipalityChoice.HELSINKI

    # Relations
    reservation_unit = ForeignKeyFactory("tests.factories.ReservationUnitFactory")
    user = ForeignKeyFactory("tests.factories.UserFactory", required=True)
    reservation_series = ForeignKeyFactory("tests.factories.ReservationSeriesFactory")
    deny_reason = ForeignKeyFactory("tests.factories.ReservationDenyReasonFactory")
    purpose = ForeignKeyFactory("tests.factories.ReservationPurposeFactory")
    age_group = ForeignKeyFactory("tests.factories.AgeGroupFactory")

    payment_order = ReverseOneToOneFactory("tests.factories.PaymentOrderFactory")
    price_lines = ReverseForeignKeyFactory("tests.factories.ReservationPriceLineFactory")

    @classmethod
    def create_for_reservation_unit(cls, reservation_unit: ReservationUnit, **kwargs: Any) -> Reservation:
        """Create a Reservation for a ReservationUnit with its buffer times."""
        kwargs.setdefault("state", ReservationStateChoice.CREATED)

        buffer_time_before = reservation_unit.buffer_time_before
        buffer_time_after = reservation_unit.buffer_time_after

        # Whole-day buffers depend on the reservation times, like when a reservation is created through the API.
        if reservation_unit.reservation_block_whole_day and "begins_at" in kwargs and "ends_at" in kwargs:
            buffer_time_before = reservation_unit.actions.get_actual_before_buffer(
                Instant(kwargs["begins_at"])
            ).to_stdlib()
            buffer_time_after = reservation_unit.actions.get_actual_after_buffer(Instant(kwargs["ends_at"])).to_stdlib()

        return cls.create(
            buffer_time_before=buffer_time_before,
            buffer_time_after=buffer_time_after,
            reservation_unit=reservation_unit,
            **kwargs,
        )

    @classmethod
    def create_for_time_adjustment(cls, **kwargs: Any) -> Reservation:
        """Create a Reservation for a single ReservationUnit in the necessary state for time adjustment."""
        from .reservable_time_span import ReservableTimeSpanFactory
        from .reservation_unit import ReservationUnitFactory
        from .space import SpaceFactory
        from .unit import UnitFactory

        unit = UnitFactory.create()
        space = SpaceFactory.create(unit=unit)

        sub_kwargs = cls.pop_sub_kwargs("reservation_unit", kwargs)
        sub_kwargs.setdefault("origin_hauki_resource__id", "987")
        sub_kwargs.setdefault("cancellation_rule__can_be_cancelled_time_before", datetime.timedelta(0))
        sub_kwargs.setdefault("spaces", [space])
        sub_kwargs.setdefault("unit", unit)
        sub_kwargs.setdefault("own_price__amount", Decimal(0))
        reservation_unit = ReservationUnitFactory.create(**sub_kwargs)

        day_start = local_start_of_day()
        ReservableTimeSpanFactory.create(
            resource=reservation_unit.origin_hauki_resource,
            start_datetime=day_start - datetime.timedelta(days=1),
            end_datetime=day_start + datetime.timedelta(days=3),
        )

        begin = next_hour(plus_hours=1)
        kwargs.setdefault("state", ReservationStateChoice.CONFIRMED)
        kwargs.setdefault("type", ReservationTypeChoice.NORMAL)
        kwargs.setdefault("begins_at", begin)
        kwargs.setdefault("ends_at", begin + datetime.timedelta(hours=1))
        kwargs.setdefault("reservation_unit", reservation_unit)
        return cls.create(**kwargs)

    @classmethod
    def create_for_cancellation(cls, **kwargs: Any) -> Reservation:
        """Create a Reservation for a single ReservationUnit in the necessary state for cancellation."""
        from .reservation_unit import ReservationUnitFactory

        sub_kwargs = cls.pop_sub_kwargs("reservation_unit", kwargs)
        sub_kwargs.setdefault("cancellation_rule__can_be_cancelled_time_before", datetime.timedelta(hours=1))
        reservation_unit = ReservationUnitFactory.create(**sub_kwargs)

        begin = next_hour(plus_hours=1)
        kwargs.setdefault("state", ReservationStateChoice.CONFIRMED)
        kwargs.setdefault("type", ReservationTypeChoice.NORMAL)
        kwargs.setdefault("begins_at", begin)
        kwargs.setdefault("ends_at", begin + datetime.timedelta(hours=1))
        kwargs.setdefault("reservation_unit", reservation_unit)
        return cls.create(**kwargs)

    @classmethod
    def create_for_confirmation(cls, **kwargs: Any) -> Reservation:
        """Create a Reservation for a single ReservationUnit in the necessary state for confirmation."""
        from .payment_accounting import PaymentAccountingFactory
        from .reservable_time_span import ReservableTimeSpanFactory
        from .reservation_unit import ReservationUnitFactory

        sub_kwargs = cls.pop_sub_kwargs("reservation_unit", kwargs)
        sub_kwargs.setdefault("origin_hauki_resource__id", "987")
        # Give `reservation_unit__payment_product=None` to create the reservation unit without a payment product.
        if "payment_product" not in sub_kwargs:
            sub_kwargs.setdefault("payment_product__id", uuid.uuid4())
        sub_kwargs.setdefault("payment_accounting", PaymentAccountingFactory.create())
        sub_kwargs.setdefault("own_price__amount", Decimal(20))
        sub_kwargs.setdefault("payment_type", PaymentType.ON_SITE)
        reservation_unit = ReservationUnitFactory.create(**sub_kwargs)

        day_start = local_start_of_day()
        ReservableTimeSpanFactory.create(
            resource=reservation_unit.origin_hauki_resource,
            start_datetime=day_start - datetime.timedelta(days=1),
            end_datetime=day_start + datetime.timedelta(days=2),
        )

        begin = next_hour(plus_hours=1)
        kwargs.setdefault("state", ReservationStateChoice.CREATED)
        kwargs.setdefault("begins_at", begin)
        kwargs.setdefault("ends_at", begin + datetime.timedelta(hours=1))
        kwargs.setdefault("reservation_unit", reservation_unit)
        kwargs.setdefault("price_lines__amount", Decimal("12.4"))
        kwargs.setdefault("price_lines__tax_percentage", Decimal("25.5"))

        payment_product = reservation_unit.payment_products.first()
        if payment_product is not None:
            kwargs.setdefault("price_lines__sales_item", payment_product.sales_item)
        kwargs.setdefault("price_lines__tax_level__rates__percentage", Decimal("25.5"))
        return cls.create(**kwargs)

    @classmethod
    def create_for_update(cls, **kwargs: Any) -> Reservation:
        """Create a Reservation for a single ReservationUnit in the necessary state for general updates."""
        kwargs.setdefault("state", ReservationStateChoice.CREATED)
        return cls.create_for_time_adjustment(**kwargs)

    @classmethod
    def create_for_staff_update(cls, **kwargs: Any) -> Reservation:
        """Create a Reservation for a single ReservationUnit in the necessary state for staff updates."""
        from .reservation_unit import ReservationUnitFactory

        sub_kwargs = cls.pop_sub_kwargs("reservation_unit", kwargs)
        reservation_unit = ReservationUnitFactory.create(**sub_kwargs)

        begin = next_hour(plus_hours=1)
        kwargs.setdefault("state", ReservationStateChoice.CONFIRMED)
        kwargs.setdefault("begins_at", begin)
        kwargs.setdefault("ends_at", begin + datetime.timedelta(hours=1))
        kwargs.setdefault("reservation_unit", reservation_unit)
        return cls.create(**kwargs)

    @classmethod
    def create_for_delete(cls, **kwargs: Any) -> Reservation:
        """Create a Reservation for a single ReservationUnit in the necessary state for deletion."""
        from .reservation_unit import ReservationUnitFactory

        sub_kwargs = cls.pop_sub_kwargs("reservation_unit", kwargs)
        reservation_unit = ReservationUnitFactory.create(**sub_kwargs)

        begin = next_hour(plus_hours=1)
        kwargs.setdefault("state", ReservationStateChoice.CREATED)
        kwargs.setdefault("begins_at", begin)
        kwargs.setdefault("ends_at", begin + datetime.timedelta(hours=1))
        kwargs.setdefault("reservation_unit", reservation_unit)
        return cls.create(**kwargs)

    @classmethod
    def create_for_deny(cls, **kwargs: Any) -> Reservation:
        """Create a Reservation for a single ReservationUnit in the necessary state for denying it."""
        from .reservation_unit import ReservationUnitFactory

        sub_kwargs = cls.pop_sub_kwargs("reservation_unit", kwargs)
        reservation_unit = ReservationUnitFactory.create(**sub_kwargs)

        begin = next_hour(plus_hours=1)
        kwargs.setdefault("state", ReservationStateChoice.REQUIRES_HANDLING)
        kwargs.setdefault("type", ReservationTypeChoice.NORMAL)
        kwargs.setdefault("begins_at", begin)
        kwargs.setdefault("ends_at", begin + datetime.timedelta(hours=1))
        kwargs.setdefault("reservation_unit", reservation_unit)
        return cls.create(**kwargs)

    @classmethod
    def create_for_approve(cls, **kwargs: Any) -> Reservation:
        """Create a Reservation for a single ReservationUnit in the necessary state for approving it."""
        from .reservation_unit import ReservationUnitFactory

        sub_kwargs = cls.pop_sub_kwargs("reservation_unit", kwargs)
        reservation_unit = ReservationUnitFactory.create(**sub_kwargs)

        begin = next_hour(plus_hours=1)
        kwargs.setdefault("state", ReservationStateChoice.REQUIRES_HANDLING)
        kwargs.setdefault("type", ReservationTypeChoice.NORMAL)
        kwargs.setdefault("begins_at", begin)
        kwargs.setdefault("ends_at", begin + datetime.timedelta(hours=1))
        kwargs.setdefault("reservation_unit", reservation_unit)
        return cls.create(**kwargs)

    @classmethod
    def create_for_refund(cls, **kwargs: Any) -> Reservation:
        """Create a Reservation for a single ReservationUnit in the necessary state for refunding it."""
        from .reservation_unit import ReservationUnitFactory

        sub_kwargs = cls.pop_sub_kwargs("reservation_unit", kwargs)
        reservation_unit = ReservationUnitFactory.create(**sub_kwargs)

        begin = next_hour(plus_hours=-1)
        kwargs.setdefault("state", ReservationStateChoice.DENIED)
        kwargs.setdefault("begins_at", begin - datetime.timedelta(hours=2))
        kwargs.setdefault("ends_at", begin - datetime.timedelta(hours=1))
        kwargs.setdefault("price_lines__amount", Decimal("12.4"))
        kwargs.setdefault("price_lines__tax_percentage", Decimal("24.0"))
        kwargs.setdefault("payment_order__status", OrderStatus.PAID)
        kwargs.setdefault("payment_order__price_net", Decimal("10.0"))
        kwargs.setdefault("payment_order__price_vat", Decimal("2.4"))
        kwargs.setdefault("payment_order__price_total", Decimal("12.4"))
        kwargs.setdefault("reservation_unit", reservation_unit)
        return cls.create(**kwargs)

    @classmethod
    def create_for_requires_handling(cls, **kwargs: Any) -> Reservation:
        """Create a Reservation for a single ReservationUnit in the necessary state for setting handling required."""
        from .reservation_unit import ReservationUnitFactory

        sub_kwargs = cls.pop_sub_kwargs("reservation_unit", kwargs)
        sub_kwargs.setdefault("own_price__amount", Decimal(0))
        reservation_unit = ReservationUnitFactory.create(**sub_kwargs)

        begin = next_hour(plus_hours=1)
        kwargs.setdefault("state", ReservationStateChoice.CONFIRMED)
        kwargs.setdefault("type", ReservationTypeChoice.NORMAL)
        kwargs.setdefault("begins_at", begin)
        kwargs.setdefault("ends_at", begin + datetime.timedelta(hours=1))
        kwargs.setdefault("reservation_unit", reservation_unit)
        return cls.create(**kwargs)

    @classmethod
    def create_with_pending_payment(cls, **kwargs: Any) -> Reservation:
        from .reservation_unit import ReservationUnitFactory

        sub_kwargs = cls.pop_sub_kwargs("reservation_unit", kwargs)
        sub_kwargs.setdefault("payment_product__id", uuid.uuid4())
        sub_kwargs.setdefault("own_price__amount", Decimal(20))
        sub_kwargs.setdefault("own_price__tax_level__rates__percentage", Decimal("25.5"))
        sub_kwargs.setdefault("payment_type", PaymentType.ONLINE)

        reservation_unit = ReservationUnitFactory.create(**sub_kwargs)

        begin = next_hour(plus_hours=1)
        due_by = begin + datetime.timedelta(days=3)

        kwargs.setdefault("state", ReservationStateChoice.CONFIRMED)
        kwargs.setdefault("type", ReservationTypeChoice.NORMAL)
        kwargs.setdefault("begins_at", begin)
        kwargs.setdefault("ends_at", begin + datetime.timedelta(hours=1))
        kwargs.setdefault("reservation_unit", reservation_unit)

        kwargs.setdefault("payment_order__status", OrderStatus.PENDING)
        kwargs.setdefault("payment_order__payment_type", PaymentType.ONLINE)
        kwargs.setdefault("payment_order__price_net", Decimal("10.0"))
        kwargs.setdefault("payment_order__price_vat", Decimal("2.4"))
        kwargs.setdefault("payment_order__price_total", Decimal("12.4"))
        kwargs.setdefault("payment_order__handled_payment_due_by", due_by)
        kwargs.setdefault("price_lines__amount", Decimal("12.4"))
        kwargs.setdefault("price_lines__tax_percentage", Decimal("24.0"))
        kwargs.setdefault("price_lines__sales_item", reservation_unit.payment_products.get().sales_item)
        kwargs.setdefault("price_lines__tax_level__rates__percentage", Decimal("25.5"))

        return cls.create(**kwargs)


class NextDateError(Exception): ...


class ReservationBuilder(ModelFactoryBuilder[Reservation]):
    factory = ReservationFactory

    def for_user(self, user: User) -> Self:
        self.set(
            user=user,
            reservee_first_name=user.first_name,
            reservee_last_name=user.last_name,
            reservee_email=user.email,
        )
        return self

    def for_reservation_unit(self, reservation_unit: ReservationUnit) -> Self:
        min_persons = reservation_unit.min_persons or 0
        max_persons = reservation_unit.max_persons or (min_persons + 10)
        self.set(
            num_persons=random.randint(min_persons, max_persons),
            buffer_time_before=reservation_unit.buffer_time_before,
            buffer_time_after=reservation_unit.buffer_time_after,
        )

        if self.kwargs.get("begins_at") and self.kwargs.get("ends_at"):
            self.set(
                buffer_time_before=reservation_unit.actions.get_actual_before_buffer(
                    Instant(self.kwargs["begins_at"])
                ).to_stdlib(),
                buffer_time_after=reservation_unit.actions.get_actual_after_buffer(
                    Instant(self.kwargs["ends_at"])
                ).to_stdlib(),
            )

        return self

    def for_reservee_type(self, reservee_type: ReserveeType) -> Self:
        match reservee_type:
            case ReserveeType.COMPANY:
                return self.for_company()
            case ReserveeType.NONPROFIT:
                return self.for_nonprofit()
            case ReserveeType.INDIVIDUAL:
                return self.for_individual()

    def for_state(self, state: ReservationStateChoice) -> Self:
        self.set(state=state)
        match state:
            case ReservationStateChoice.CONFIRMED:
                return self.set(
                    handled_at=local_datetime(),
                    confirmed_at=local_datetime(),
                )
            case ReservationStateChoice.CANCELLED:
                return self.set(
                    confirmed_at=local_datetime(),
                    cancel_details="[CANCEL DETAILS]",
                    cancel_reason__reason="[CANCEL REASON]",
                )
            case ReservationStateChoice.DENIED:
                return self.set(
                    handled_at=local_datetime(),
                    confirmed_at=local_datetime(),
                    deny_reason__reason="[DENY REASON]",
                )
        return self

    def for_company(self) -> Self:
        self.set(
            reservee_type=ReserveeType.COMPANY,
            reservee_organisation_name=self.factory.reservee_organisation_name.generate(),
            reservee_identifier=self.factory.reservee_identifier.generate(),
        )
        return self

    def for_nonprofit(self, *, unregistered: bool = False) -> Self:
        self.set(
            reservee_type=ReserveeType.NONPROFIT,
            reservee_organisation_name="",
            reservee_identifier="" if unregistered else self.factory.reservee_identifier.generate(),
        )
        return self

    def for_individual(self) -> Self:
        self.set(
            reservee_type=ReserveeType.INDIVIDUAL,
            reservee_organisation_name="",
            reservee_identifier="",
        )
        return self

    def starting_at(
        self,
        begins_at: datetime.datetime,
        reservation_unit: ReservationUnit,
        *,
        allow_overnight: bool = False,
    ) -> Self:
        """Add begin datetime and end datetime based on given reservation unit's allowed durations."""
        assert reservation_unit.min_reservation_duration is not None
        assert reservation_unit.max_reservation_duration is not None

        min_hours = math.ceil(reservation_unit.min_reservation_duration.total_seconds() / 3600)
        max_hours = math.ceil(reservation_unit.max_reservation_duration.total_seconds() / 3600)

        if not allow_overnight:
            # Reservation must end before midnight (=hour is 23)
            max_hours = min(max_hours, 23 - begins_at.hour)

            # If reservations cannot be this short on this day, go to the next day.
            if max_hours < min_hours:
                raise NextDateError

        duration = random.choice(range(min_hours, max_hours + 1))  # '+ 1' is for inclusive range maximum
        ends_at = begins_at + datetime.timedelta(hours=duration)

        self.set(
            begins_at=begins_at,
            ends_at=ends_at,
            buffer_time_before=reservation_unit.actions.get_actual_before_buffer(Instant(begins_at)).to_stdlib(),
            buffer_time_after=reservation_unit.actions.get_actual_after_buffer(Instant(ends_at)).to_stdlib(),
        )

        return self
