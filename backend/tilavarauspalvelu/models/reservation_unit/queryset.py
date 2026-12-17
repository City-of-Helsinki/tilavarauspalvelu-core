import datetime
from itertools import islice
from typing import TYPE_CHECKING, Any, Protocol, Self, TypedDict, TypeVar

from django.contrib.postgres.search import SearchVector
from django.db import connections, models
from django.db.models import Q, prefetch_related_objects
from lookup_property import L

from tilavarauspalvelu.models import ReservationUnit, ReservationUnitAccessType
from tilavarauspalvelu.models._base import ModelManager, TranslatedModelQuerySet
from tilavarauspalvelu.services.first_reservable_time.first_reservable_time_helper import FirstReservableTimeHelper
from utils.date_utils import local_date
from utils.db import ArrayUnnest, CoalesceEmpty, Now, SubqueryArray

if TYPE_CHECKING:
    from collections.abc import Callable, Generator, Mapping
    from decimal import Decimal

    from django_stubs_ext import WithAnnotations
    from query_optimizer.validators import PaginationArgs

    from tilavarauspalvelu.enums import AccessType

    class FirstReservableTimeAnnotations(TypedDict):
        is_closed: bool
        first_reservable_datetime: datetime.datetime | None
        effective_access_type: str | None

    type ReservationUnitWithFirstReservableTime = WithAnnotations[ReservationUnit, FirstReservableTimeAnnotations]

    class _TranslatedName(Protocol):
        name_fi: str | None
        name_en: str | None
        name_sv: str | None


__all__ = [
    "ReservationUnitManager",
    "ReservationUnitQuerySet",
]


type ReservationUnitPK = int


def _get_vector_translation_fallback(obj: _TranslatedName | None, lang: str) -> str:
    if obj is None:
        return ""

    match lang:
        case "en":
            name = obj.name_en
        case "sv":
            name = obj.name_sv
        case _:
            name = obj.name_fi

    return name or obj.name_fi or ""


_TModel_co = TypeVar("_TModel_co", bound=ReservationUnit, covariant=True, default=ReservationUnit)
_TRow_co = TypeVar("_TRow_co", covariant=True, default=ReservationUnit)


class ReservationUnitQuerySet(TranslatedModelQuerySet[_TModel_co, _TRow_co]):
    def with_first_reservable_time(
        self: ReservationUnitQuerySet,
        *,
        filter_date_start: datetime.date | None,
        filter_date_end: datetime.date | None,
        filter_time_start: datetime.time | None,
        filter_time_end: datetime.time | None,
        minimum_duration_minutes: float | Decimal | None,
        show_only_reservable: bool = False,
        pagination_args: PaginationArgs | None = None,
        cache_key: str = "",
    ) -> ReservationUnitQuerySet[ReservationUnitWithFirstReservableTime, ReservationUnitWithFirstReservableTime]:
        """Annotate the queryset with `first_reservable_time` and `is_closed` for each reservation unit."""
        helper = FirstReservableTimeHelper(
            reservation_unit_queryset=self,
            filter_date_start=filter_date_start,
            filter_date_end=filter_date_end,
            filter_time_start=filter_time_start,
            filter_time_end=filter_time_end,
            minimum_duration_minutes=minimum_duration_minutes,
            show_only_reservable=show_only_reservable,
            pagination_args=pagination_args,
            cache_key=cache_key,
        )
        helper.calculate_all_first_reservable_times()
        return helper.get_annotated_queryset()

    @property
    def affected_reservation_unit_ids(self) -> models.QuerySet[ReservationUnit, Mapping[str, Any]]:
        """
        Get a "values" queryset of reservation unit ids that affect a given reservation unit in the queryset.
        This can be used in two ways:

        >>> sq = ReservationUnit.objects.filter(...)
        >>>
        >>> # 1
        >>> qs.filter(reservation_unit__in=Subquery(sq.affected_reservation_unit_ids))
        >>>
        >>> # 2
        >>> qs.annotate(affected=SubqueryArray(sq.affected_reservation_unit_ids, agg_field="ids", distinct=True))
        """
        return (
            self
            .annotate(ids=ArrayUnnest("reservation_unit_hierarchy__related_reservation_unit_ids"))
            .values("ids")
            .distinct()
        )

    def reservation_units_with_common_hierarchy(self) -> ReservationUnitQuerySet:
        """
        Get a new queryset of reservation units that share a common hierarchy
        with any reservation unit in the original queryset.
        """
        ids = models.Subquery(self.affected_reservation_unit_ids)
        return ReservationUnit.objects.alias(ids=ids).filter(pk__in=models.F("ids"))

    def hooked_iterator(
        self: ReservationUnitQuerySet,
        hook: Callable[[list[ReservationUnit]], None],
        *,
        chunk_size: int,
    ) -> Generator[ReservationUnit]:
        """A `QuerySet.iterator()` that calls the given hook for each chunk of results before yielding them."""
        chunked_fetch = not connections[self.db].settings_dict.get("DISABLE_SERVER_SIDE_CURSORS")
        iterable = self._iterable_class(self, chunked_fetch=chunked_fetch, chunk_size=chunk_size)
        iterator = iter(iterable)  # type: ignore[call-overload]

        # Close the server-side cursor when the caller stops early. If garbage collection closes it later,
        # the CLOSE can run in a later transaction on the same connection, fail, and abort that transaction.
        try:
            while results := list(islice(iterator, chunk_size)):
                prefetch_related_objects(results, *self._prefetch_related_lookups)  # type: ignore[attr-defined]
                hook(results)
                yield from results
        finally:
            iterator.close()

    def with_publishing_state_in(self, states: list[str]) -> Self:
        return self.filter(L(publishing_state__in=states))

    def with_reservation_state_in(self, states: list[str]) -> Self:
        return self.filter(L(reservation_state__in=states))

    def with_available_access_types_on_period(
        self,
        begin_date: datetime.date | None = None,  # inclusive
        end_date: datetime.date | None = None,  # inclusive
    ) -> Self:
        """Add annotation of all access types that are used on the given date range."""
        period_start = models.Value(begin_date or local_date())
        period_end = models.Value(end_date or datetime.date.max)

        return self.annotate(
            available_access_types=SubqueryArray(
                queryset=(
                    ReservationUnitAccessType.objects
                    .filter(reservation_unit=models.OuterRef("pk"))
                    .filter(L(end_date__gt=period_start) & models.Q(begin_date__lte=period_end))
                    .values("access_type")
                ),
                agg_field="access_type",
                coalesce_output_type="varchar",
                output_field=models.CharField(null=True),
            )
        )

    def with_access_type_at(
        self,
        allowed_access_types: list[AccessType | str],
        begin_date: datetime.date | None = None,  # inclusive
        end_date: datetime.date | None = None,  # inclusive
    ) -> Self:
        """Filter to reservation units that have any of the allowed access types on the given date range."""
        return self.with_available_access_types_on_period(
            begin_date=begin_date,
            end_date=end_date,
        ).filter(available_access_types__overlap=allowed_access_types)

    def published(self) -> Self:
        return self.filter(is_draft=False, is_archived=False)

    @property
    def _is_visible(self) -> Q:
        return (
            Q(publish_begins_at__lte=Now())  #
            | Q(publish_begins_at__isnull=True)
        ) & (
            Q(publish_ends_at__gt=Now())  #
            | Q(publish_ends_at__isnull=True)
            | Q(publish_ends_at__lt=models.F("publish_begins_at"))
        )

    def visible(self) -> Self:
        return self.published().filter(self._is_visible)

    def hidden(self) -> Self:
        return self.published().exclude(self._is_visible)

    def update_search_vectors(self: ReservationUnitQuerySet, pks: list[int] | None = None) -> None:
        qs = self.select_related(
            "unit",
            "reservation_unit_type",
        ).prefetch_related(
            "spaces",
            "resources",
            "intended_uses",
            "equipments",
        )
        if pks is not None:
            qs = qs.filter(pk__in=pks)

        reservation_units: list[ReservationUnit] = list(qs)

        for reservation_unit in reservation_units:
            for lang, config in (("fi", "finnish"), ("en", "english"), ("sv", "swedish")):
                setattr(
                    reservation_unit,
                    f"search_vector_{lang}",
                    # The weights rank matches in the name highest when ordering by search rank.
                    (
                        SearchVector(
                            # Use translated fields with fallback to Finnish if empty
                            CoalesceEmpty(
                                models.F(f"name_{lang}"),
                                models.F("name_fi"),
                                output_field=models.CharField(),
                            ),
                            config=config,
                            weight="A",
                        )
                        + SearchVector(
                            # Joins are not allowed in search vectors, so we compute them as values beforehand.
                            models.Value(
                                _get_vector_translation_fallback(reservation_unit.unit, lang),
                                output_field=models.CharField(),
                            ),
                            models.Value(
                                _get_vector_translation_fallback(reservation_unit.reservation_unit_type, lang),
                                output_field=models.CharField(),
                            ),
                            #
                            # Additional search terms
                            models.Value(
                                " ".join(term for term in reservation_unit.search_terms),
                                output_field=models.CharField(),
                            ),
                            models.Value(
                                " ".join(term for term in reservation_unit.unit.search_terms),
                                output_field=models.CharField(),
                            ),
                            config=config,
                            weight="B",
                        )
                        + SearchVector(
                            models.F("pk"),
                            CoalesceEmpty(
                                models.F(f"description_{lang}"),
                                models.F("description_fi"),
                                output_field=models.CharField(),
                            ),
                            models.Value(
                                " ".join(
                                    name
                                    for inst in reservation_unit.spaces.all()
                                    if (name := _get_vector_translation_fallback(inst, lang))
                                ),
                                output_field=models.CharField(),
                            ),
                            models.Value(
                                " ".join(
                                    name
                                    for inst in reservation_unit.resources.all()
                                    if (name := _get_vector_translation_fallback(inst, lang))
                                ),
                                output_field=models.CharField(),
                            ),
                            models.Value(
                                " ".join(
                                    name
                                    for inst in reservation_unit.intended_uses.all()
                                    if (name := _get_vector_translation_fallback(inst, lang))
                                ),
                                output_field=models.CharField(),
                            ),
                            models.Value(
                                " ".join(
                                    name
                                    for inst in reservation_unit.equipments.all()
                                    if (name := _get_vector_translation_fallback(inst, lang))
                                ),
                                output_field=models.CharField(),
                            ),
                            config=config,
                            weight="C",
                        )
                    ),
                )

        self.model.objects.bulk_update(
            reservation_units,
            ["search_vector_fi", "search_vector_en", "search_vector_sv"],
        )


# Historical models in migrations use this manager, and modeltranslation does not register them.
# So this manager cannot be a `TranslatedModelManager`.
class ReservationUnitManager(ModelManager[ReservationUnit, ReservationUnitQuerySet]):
    use_in_migrations = True

    # We need to redefine '__eq__' here because `use_in_migrations=True` and this manager is lazy loaded
    # in the model class. Django's migration system thinks that the lazy loaded manager is a different
    # class than the one in the migration history, and will therefore always try to update the manager.
    #
    # This implementation defers to the 'LazyModelManager.__eq__' implementation when the manager is not
    # yet loaded, which then loads the manager and compares the actual managers there.
    def __eq__(self, other: object) -> bool:
        if not isinstance(other, type(self)):
            return NotImplemented
        # 'BaseManager.__new__' sets '_constructor_args', but the Django stubs do not include it.
        return self._constructor_args == other._constructor_args  # type: ignore[attr-defined]

    # Copied from 'BaseManager.__hash__'
    def __hash__(self) -> int:
        return id(self)
