import dataclasses
import datetime
import enum
import functools
import itertools
import operator
import random
from contextlib import contextmanager
from enum import StrEnum
from functools import wraps
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Any, Literal, TypeVar

import requests
from django.conf import settings
from django.db import models
from django.test import override_settings  # noqa: TID251  # The command is not a test, so it has no settings fixture.

from tilavarauspalvelu.enums import ReservationFormType
from tilavarauspalvelu.exceptions import DataCreationError
from tilavarauspalvelu.models import AffectingTimeSpan, ReservationUnit, ReservationUnitHierarchy, Space

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Generator, Iterable, Sequence
    from decimal import Decimal

    from tilavarauspalvelu.enums import (
        AccessType,
        PaymentType,
        PriceUnit,
        ReservationKind,
        ReservationStartInterval,
        ReserveeType,
        Weekday,
    )
    from tilavarauspalvelu.models import (
        AllocatedTimeSlot,
        Application,
        ApplicationSection,
        ReservationUnitCancellationRule,
        ReservationUnitOption,
        SuitableTimeRange,
    )


type TaxLevelKey = Literal["general", "reduced", "tax_free"]
TQuerySet = TypeVar("TQuerySet", bound=models.QuerySet)


def random_subset[T](
    sequence: Sequence[T],
    *,
    min_size: int = 0,
    max_size: int = 0,
    counts: list[int] | None = None,
) -> list[T]:
    """Select a random subset of the given sequence."""
    if max_size < 1:
        max_size = len(sequence)
    size = random.randint(min_size, max_size)
    return random.sample(sequence, counts=counts, k=size)


def sample_qs[TQuerySet: models.QuerySet](qs: TQuerySet, *, size: int) -> TQuerySet:
    """Select a random subset of the given QuerySet."""
    return qs.order_by("?")[:size]


def weighted_choice[T](choices: Sequence[T], weights: list[int]) -> T:
    """Select a random item from the given choices, favouring the items with higher weights."""
    return random.choices(choices, weights=weights)[0]


def with_logs[**P, T](func: Callable[P, T]) -> Callable[P, T]:
    """Log when the function is entered and exited."""
    name = func.__name__.replace("_", " ").strip()
    prefix = "Running"
    postfix = "done"
    if name.startswith("create"):
        name = name.removeprefix("create").strip()
        prefix = "Creating"
        postfix = "created"

    text_entering = f"{prefix} {name}..."
    text_exiting = f"{name.capitalize()} {postfix}!"

    @wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> T:
        print(text_entering)  # noqa: T201
        return_value = func(*args, **kwargs)
        print(text_exiting)  # noqa: T201
        return return_value

    return wrapper


@contextmanager
def turn_off_signal_updates() -> Generator[None]:
    """
    Turn off the updates that signals run after data changes.
    The caller must run the necessary updates once after the data creation.
    """
    with override_settings(
        UPDATE_AFFECTING_TIME_SPANS=False,
        UPDATE_RESERVATION_UNIT_HIERARCHY=False,
        SAVE_RESERVATION_STATISTICS=False,
        UPDATE_SEARCH_VECTORS=False,
        REBUILD_SPACE_HIERARCHY=False,
    ):
        yield


def defer_reservation_unit_create_operations[**P](func: Callable[P, None]) -> Callable[P, None]:
    """
    Defer some operations that would trigger from reservation unit and space creation through signals.
    Otherwise we would run these operations too many times when creating a lot of reservation units and spaces.
    """

    @wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> None:
        with turn_off_signal_updates():
            func(*args, **kwargs)
            print("Rebuilding space hierarchy...")  # noqa: T201
            Space.objects.rebuild()
            print("Refreshing reservation unit hierarchy...")  # noqa: T201
            ReservationUnitHierarchy.refresh()
            print("Refreshing affecting time spans...")  # noqa: T201
            AffectingTimeSpan.refresh()
            print("Refreshing search vectors...")  # noqa: T201
            ReservationUnit.objects.all().update_search_vectors()

    return wrapper


class SetName(StrEnum):
    set_1 = "Lomake 1"
    set_2 = "Lomake 2"
    set_3 = "Lomake 3"
    set_4 = "Lomake 4"
    set_5 = "Lomake 5"
    set_6 = "Lomake 6"

    value: str  # Override typing, since current inferred type is somehow wrong...

    @classmethod
    def applying_free_of_charge(cls) -> list[SetName]:
        return [cls.set_5, cls.set_6]

    @classmethod
    def non_free_of_charge_applying(cls) -> list[SetName]:
        return [cls.set_1, cls.set_2, cls.set_3, cls.set_4]

    @enum.property
    def reservation_form(self) -> ReservationFormType:
        match self:
            case SetName.set_1:
                return ReservationFormType.CONTACT_INFO_FORM
            case SetName.set_2:
                return ReservationFormType.RESERVEE_INFO_FORM
            case SetName.set_3:
                return ReservationFormType.PURPOSE_FORM
            case SetName.set_4:
                return ReservationFormType.AGE_GROUP_FORM
            case SetName.set_5:
                return ReservationFormType.PURPOSE_FORM
            case SetName.set_6:
                return ReservationFormType.AGE_GROUP_FORM
            case _:
                msg = f"Unknown reservation form for {self}"
                raise DataCreationError(msg)


def get_combinations[T](
    *,
    iterables: Iterable[Collection[Any]],
    output_type: type[T],
    limit: int = 300,
    multiplier: int = 1,
) -> Generator[T]:
    """
    Get all combinations of the given iterables.

    Note that the order of the iterables should be such that they output type can be created with positional arguments!

    Checks that the number of combinations does not exceed the given limit.
    If the limit is exceeded, raises a DataCreationError.
    """
    # Check that we won't accidentally create too many unit combinations when adding new ones.
    combinations = functools.reduce(operator.mul, (len(it) for it in iterables)) * multiplier
    if combinations > limit:
        msg = f"Calculated {combinations} combinations, which is more than the set limit of {limit}."
        raise DataCreationError(msg)

    for _ in range(multiplier):
        for product_item in itertools.product(*iterables):
            yield output_type(*product_item)


@dataclasses.dataclass(slots=True, frozen=True)
class BufferInfo:
    name: str
    before: datetime.timedelta
    after: datetime.timedelta


@dataclasses.dataclass(slots=True, frozen=True)
class DurationInfo:
    name: str
    minimum: datetime.timedelta
    maximum: datetime.timedelta


@dataclasses.dataclass(slots=True, frozen=True)
class ReservableWindowInfo:
    name: str
    minimum: int
    maximum: int


@dataclasses.dataclass(slots=True, frozen=True)
class StartIntervalInfo:
    name: str
    value: ReservationStartInterval


@dataclasses.dataclass(slots=True, frozen=True)
class CancelInfo:
    name: str
    value: Sequence[ReservationUnitCancellationRule | None]


@dataclasses.dataclass(slots=True, frozen=True)
class ReservationKindInfo:
    name: str
    value: ReservationKind


@dataclasses.dataclass(slots=True, frozen=True)
class AccessTypeInfo:
    name: str
    value: AccessType


@dataclasses.dataclass(slots=True, frozen=True)
class MaterialPriceInfo:
    name: str
    fi: str
    en: str
    sv: str


@dataclasses.dataclass(slots=True, frozen=True)
class HandlingInfo:
    name: str
    handling_required: bool


@dataclasses.dataclass(slots=True, frozen=True)
class TaxLevelInfo:
    key: TaxLevelKey


@dataclasses.dataclass(slots=True, frozen=True)
class PaymentTypeInfo:
    name: str
    payment_type: PaymentType


@dataclasses.dataclass(slots=True, frozen=True)
class PriceInfo:
    name: str
    amount: Decimal
    price_unit: PriceUnit
    can_apply_for_discount: bool


@dataclasses.dataclass(slots=True, frozen=True)
class FreeReservationUnitData:
    buffer_info: BufferInfo
    duration_info: DurationInfo
    reservable_window_info: ReservableWindowInfo
    start_interval_info: StartIntervalInfo
    cancellation_rule_info: CancelInfo
    handling_info: HandlingInfo
    access_type_info: AccessTypeInfo
    material_price_info: MaterialPriceInfo


@dataclasses.dataclass(slots=True, frozen=True)
class PaidReservationUnitData:
    duration_info: DurationInfo
    cancellation_rule_info: CancelInfo
    price_info: PriceInfo
    handling_info: HandlingInfo
    payment_type_info: PaymentTypeInfo
    tax_level_info: TaxLevelInfo


@dataclasses.dataclass(slots=True, frozen=True)
class SeasonalReservationUnitData:
    duration_info: DurationInfo
    cancellation_rule_info: CancelInfo
    reservation_kind_info: ReservationKindInfo
    access_type_info: AccessTypeInfo


@dataclasses.dataclass(frozen=True, slots=True)
class ApplicantTypeInfo:
    name: str
    applicant_type: ReserveeType
    unregistered: bool = False
    different_billing_address: bool = False


@dataclasses.dataclass(slots=True)
class SuitableTimeInfo:
    name: str
    primary_applied_weekdays: list[Weekday] = dataclasses.field(default_factory=list)
    secondary_applied_weekdays: list[Weekday] = dataclasses.field(default_factory=list)
    applied_reservations_per_week: int = 0
    # Adds an evening suitable time range on primary weekdays, so they can have two allocations.
    applied_morning_and_evening: bool = False

    def __post_init__(self) -> None:
        maximum = len(set(self.primary_applied_weekdays) | set(self.secondary_applied_weekdays))
        if self.applied_morning_and_evening:
            maximum += len(self.primary_applied_weekdays)
        if self.applied_reservations_per_week <= 0:
            self.applied_reservations_per_week = maximum
        self.applied_reservations_per_week = min(self.applied_reservations_per_week, maximum)


@dataclasses.dataclass(frozen=True, slots=True)
class SectionInfo:
    name: str
    number: int
    reservation_min_duration: datetime.timedelta = datetime.timedelta(hours=1)
    reservation_max_duration: datetime.timedelta = datetime.timedelta(hours=2)
    allocations: bool = False


@dataclasses.dataclass(frozen=True, slots=True)
class OptionInfo:
    name: str
    number: int


@dataclasses.dataclass(frozen=True, slots=True)
class ApplicationRoundData:
    applicant_type_info: ApplicantTypeInfo
    suitable_time_info: SuitableTimeInfo
    section_info: SectionInfo
    option_info: OptionInfo


@dataclasses.dataclass(frozen=True, slots=True)
class CreatedApplicationInfo:
    application: Application
    application_sections: list[ApplicationSection]
    suitable_time_ranges: list[SuitableTimeRange]
    reservation_unit_options: list[ReservationUnitOption]
    allocated_time_slots: list[AllocatedTimeSlot]


@dataclasses.dataclass(frozen=True, slots=True)
class CreatedSectionInfo:
    application_sections: list[ApplicationSection]
    suitable_time_ranges: list[SuitableTimeRange]
    reservation_unit_options: list[ReservationUnitOption]
    allocated_time_slots: list[AllocatedTimeSlot]


@dataclasses.dataclass(frozen=True, slots=True)
class AllocationTime:
    begin_time: datetime.time
    end_time: datetime.time


@dataclasses.dataclass(slots=True)
class AllocationInfo:
    allocations: dict[tuple[Annotated[int, "Res Unit PK"], Weekday], list[AllocationTime]] = dataclasses.field(
        default_factory=dict,
    )


@dataclasses.dataclass(frozen=True, slots=True)
class IntendedUseData:
    name_fi: str
    name_en: str
    name_sv: str
    image_url: str
    image_filename: str
    extension: str = ".jpg"


def get_image_path(*, image_url: str, filename: str, extension: str = ".jpg") -> str | None:
    """
    Build a new reservation unit image using the image from the given URL.
    Save image using the given filename and extension. If this function is called later for the same filename,
    and that file already exists, use the existing file instead of downloading the image again.
    """
    # Don't create images during tests, since it's slow.
    if not settings.DOWNLOAD_IMAGES_FOR_TEST_DATA:
        return None

    if not settings.MEDIA_ROOT:
        msg = f"Media root not set. Cannot save image from '{image_url}'."
        print(msg)  # noqa: T201
        return None

    path = Path(settings.MEDIA_ROOT) / settings.RESERVATION_UNIT_IMAGES_ROOT / filename
    path = path.with_suffix(extension)

    image_saved = path.exists()
    if not image_saved:
        image_saved = fetch_image(image_url, path)

    if not image_saved:
        return None

    return f"{settings.RESERVATION_UNIT_IMAGES_ROOT}/{filename}{extension}"


def fetch_image(image_url: str, path: Path) -> bool:
    """
    Fetch image from the internet and save it to the given path (including filename).
    Validate that the downloaded image is a known image format, and that it matches file extension
    in the given path. Return whether the image was saved.
    """
    if not path.suffix:
        msg = "Path must be a path to a file, not a directory."
        raise DataCreationError(msg)

    try:
        response = requests.get(image_url, timeout=8)
        response.raise_for_status()
    except Exception as error:  # noqa: BLE001
        msg = f"Could not download image from '{image_url}': {error}"
        print(msg)  # noqa: T201
        return False

    content_type = response.headers.get("Content-Type")
    if content_type == "image/jpeg":
        assert path.suffix == ".jpg", f"Mismatching file extension '{path.suffix}' and content type '{content_type}'"

    elif content_type == "image/png":
        assert path.suffix == ".png", f"Mismatching file extension '{path.suffix}' and content type '{content_type}'"

    else:
        msg = f"Unknown content type: {content_type}"
        print(msg)  # noqa: T201
        return False

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open(mode="wb") as handler:
        handler.write(response.content)

    return True
