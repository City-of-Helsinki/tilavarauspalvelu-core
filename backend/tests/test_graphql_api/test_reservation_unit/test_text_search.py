import dataclasses
from typing import TYPE_CHECKING, Literal, NamedTuple

import pytest
from graphene_django_extensions.testing.utils import parametrize_helper

from tilavarauspalvelu.models import ReservationUnit

from tests.factories import EquipmentFactory, IntendedUseFactory, ReservationUnitFactory, ResourceFactory, SpaceFactory

from .helpers import reservation_units_query

if TYPE_CHECKING:
    from pytest_django import DjangoCaptureOnCommitCallbacks, Settings

    from tests.helpers import GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


@dataclasses.dataclass
class SearchableData:
    name: str = "-"
    name_en: str | None = "-"
    name_sv: str | None = "-"
    description: str = "-"
    description_en: str = "-"
    description_sv: str = "-"
    unit__name: str = "-"
    unit__name_en: str = "-"
    unit__name_sv: str = "-"
    unit__search_terms: list[str] = dataclasses.field(default_factory=list)
    reservation_unit_type__name: str = "-"
    reservation_unit_type__name_en: str = "-"
    reservation_unit_type__name_sv: str = "-"
    spaces__name: str = "-"
    spaces__name_en: str = "-"
    spaces__name_sv: str = "-"
    resources__name: str = "-"
    resources__name_en: str = "-"
    resources__name_sv: str = "-"
    intended_uses__name: str = "-"
    intended_uses__name_en: str = "-"
    intended_uses__name_sv: str = "-"
    equipments__name: str = "-"
    equipments__name_en: str = "-"
    equipments__name_sv: str = "-"
    search_terms: list[str] = dataclasses.field(default_factory=list)


class Params(NamedTuple):
    text_search: str
    reservation_unit_data: SearchableData
    has_results: bool = True
    language: Literal["fi", "sv", "en"] = "fi"


@pytest.mark.parametrize(
    **parametrize_helper({
        "no results": Params(
            text_search="foo",
            reservation_unit_data=SearchableData(),
            has_results=False,
        ),
        "match name fi": Params(
            text_search="foo",
            reservation_unit_data=SearchableData(name="foo"),
        ),
        "match name en": Params(
            text_search="foo",
            reservation_unit_data=SearchableData(name_en="foo"),
            language="en",
        ),
        "match name sv": Params(
            text_search="foo",
            reservation_unit_data=SearchableData(name_sv="foo"),
            language="sv",
        ),
        "dont match different language name": Params(
            text_search="foo",
            reservation_unit_data=SearchableData(name="foo", name_sv="bar"),
            language="sv",
            has_results=False,
        ),
        "match different language name if missing none": Params(
            text_search="foo",
            reservation_unit_data=SearchableData(name="foo", name_sv=None),
            language="sv",
        ),
        "match different language name if missing empty": Params(
            text_search="foo",
            reservation_unit_data=SearchableData(name="foo", name_sv=""),
            language="sv",
        ),
        "match name prefix": Params(
            text_search="post",
            reservation_unit_data=SearchableData(name="postal"),
        ),
        "match name postfix": Params(
            text_search="room",
            reservation_unit_data=SearchableData(name="workroom"),
        ),
        "match name postfix with another search term": Params(
            text_search="room foo",
            reservation_unit_data=SearchableData(name="workroom", unit__name="foo"),
        ),
        "match name postfix with another search term sv": Params(
            text_search="rum foo",
            reservation_unit_data=SearchableData(name_sv="arbetsrum", unit__name_sv="foo"),
            language="sv",
        ),
        "match name postfix of a compound word with another search term": Params(
            text_search="huone kallio",
            reservation_unit_data=SearchableData(name="Kokoushuone", unit__name="Kallion nuorisotalo"),
        ),
        "dont match name postfix if another search term is not found": Params(
            text_search="room foo",
            reservation_unit_data=SearchableData(name="workroom"),
            has_results=False,
        ),
        "match name with trailing backslash": Params(
            text_search="foo\\",
            reservation_unit_data=SearchableData(name="foo"),
        ),
        "match name with backslash between words": Params(
            text_search="foo\\bar",
            reservation_unit_data=SearchableData(name="foo bar"),
        ),
        "match name with a standalone backslash": Params(
            text_search="foo \\",
            reservation_unit_data=SearchableData(name="foo"),
        ),
        "match name with a stop word en": Params(
            text_search="the foo",
            reservation_unit_data=SearchableData(name_en="foo"),
            language="en",
        ),
        "match name with a stop word fi": Params(
            text_search="foo ja bar",
            reservation_unit_data=SearchableData(name="foo", unit__name="bar"),
        ),
        "match description fi": Params(
            text_search="kuvaus",
            reservation_unit_data=SearchableData(description="Tässä on kuvaus minun yksikkööni"),
        ),
        "match description en": Params(
            text_search="description",
            reservation_unit_data=SearchableData(description_en="Here is a description of my unit"),
            language="en",
        ),
        "match description ev": Params(
            text_search="beskrivning",
            reservation_unit_data=SearchableData(description_sv="Här är en beskrivning av min enhet"),
            language="sv",
        ),
        "match description p-tags": Params(
            text_search="kuvaus",
            reservation_unit_data=SearchableData(description="<p>Tässä on kuvaus minun yksikkööni</p>"),
        ),
        "match description p-tags split": Params(
            text_search="kuvaus",
            reservation_unit_data=SearchableData(description="<p>Tässä on</p><p>kuvaus minun yksikkööni</p>"),
        ),
        "match unit name fi": Params(
            text_search="foo",
            reservation_unit_data=SearchableData(unit__name="foo"),
        ),
        "match unit name en": Params(
            text_search="foo",
            reservation_unit_data=SearchableData(unit__name_en="foo"),
            language="en",
        ),
        "match unit name sv": Params(
            text_search="foo",
            reservation_unit_data=SearchableData(unit__name_sv="foo"),
            language="sv",
        ),
        "dont match unit different language name": Params(
            text_search="foo",
            reservation_unit_data=SearchableData(unit__name="foo", unit__name_sv="bar"),
            language="sv",
            has_results=False,
        ),
        "match unit different language name if missing": Params(
            text_search="foo",
            reservation_unit_data=SearchableData(unit__name="foo", unit__name_sv=""),
            language="sv",
        ),
        "match reservation unit type name fi": Params(
            text_search="foo",
            reservation_unit_data=SearchableData(reservation_unit_type__name="foo"),
        ),
        "match reservation unit type name en": Params(
            text_search="foo",
            reservation_unit_data=SearchableData(reservation_unit_type__name_en="foo"),
            language="en",
        ),
        "match reservation unit type name sv": Params(
            text_search="foo",
            reservation_unit_data=SearchableData(reservation_unit_type__name_sv="foo"),
            language="sv",
        ),
        "match space name fi": Params(
            text_search="foo",
            reservation_unit_data=SearchableData(spaces__name="foo"),
        ),
        "match space name en": Params(
            text_search="foo",
            reservation_unit_data=SearchableData(spaces__name_en="foo"),
            language="en",
        ),
        "match space name sv": Params(
            text_search="foo",
            reservation_unit_data=SearchableData(spaces__name_sv="foo"),
            language="sv",
        ),
        "match resource name fi": Params(
            text_search="foo",
            reservation_unit_data=SearchableData(resources__name="foo"),
        ),
        "match resource name en": Params(
            text_search="foo",
            reservation_unit_data=SearchableData(resources__name_en="foo"),
            language="en",
        ),
        "match resource name sv": Params(
            text_search="foo",
            reservation_unit_data=SearchableData(resources__name_sv="foo"),
            language="sv",
        ),
        "match intended use name fi": Params(
            text_search="foo",
            reservation_unit_data=SearchableData(intended_uses__name="foo"),
        ),
        "match intended use name en": Params(
            text_search="foo",
            reservation_unit_data=SearchableData(intended_uses__name_en="foo"),
            language="en",
        ),
        "match intended use name sv": Params(
            text_search="foo",
            reservation_unit_data=SearchableData(intended_uses__name_sv="foo"),
            language="sv",
        ),
        "match equipment name fi": Params(
            text_search="foo",
            reservation_unit_data=SearchableData(equipments__name="foo"),
        ),
        "match equipment name en": Params(
            text_search="foo",
            reservation_unit_data=SearchableData(equipments__name_en="foo"),
            language="en",
        ),
        "match equipment name sv": Params(
            text_search="foo",
            reservation_unit_data=SearchableData(equipments__name_sv="foo"),
            language="sv",
        ),
        "match search terms fi": Params(
            text_search="foo",
            reservation_unit_data=SearchableData(search_terms=["foo"]),
        ),
        "match search terms en": Params(
            text_search="foo",
            reservation_unit_data=SearchableData(search_terms=["foo"]),
            language="en",
        ),
        "match search terms sv": Params(
            text_search="foo",
            reservation_unit_data=SearchableData(search_terms=["foo"]),
            language="sv",
        ),
        "match different grammatical case": Params(
            text_search="tila pukinmäessä",
            reservation_unit_data=SearchableData(description="tila sijaitsee pukinmäen kirjaston vieressä"),
        ),
        "not all search terms are found": Params(
            text_search="tenniskenttä kannelmäki",
            reservation_unit_data=SearchableData(description="Tämä on uusi tenniskenttä"),
            has_results=False,
        ),
        "match unit search terms fi": Params(
            text_search="foo",
            reservation_unit_data=SearchableData(unit__search_terms=["foo"]),
        ),
        "match unit search terms en": Params(
            text_search="foo",
            reservation_unit_data=SearchableData(unit__search_terms=["foo"]),
            language="en",
        ),
        "match unit search terms sv": Params(
            text_search="foo",
            reservation_unit_data=SearchableData(unit__search_terms=["foo"]),
            language="sv",
        ),
    })
)
def test_reservation_unit__filter__by_text_search(
    graphql: GraphQLClient,
    text_search: str,
    reservation_unit_data: SearchableData,
    has_results: bool,
    language: Literal["fi", "sv", "en"],
) -> None:
    ReservationUnitFactory.create(**dataclasses.asdict(reservation_unit_data))
    ReservationUnit.objects.update_search_vectors()

    graphql.login_with_superuser(preferred_language=language)

    query = reservation_units_query(text_search=text_search)
    response = graphql(query)

    assert response.has_errors is False, response

    assert len(response.edges) == (1 if has_results else 0)


def test_reservation_unit__filter__by_text_search__and_other_filters(graphql: GraphQLClient) -> None:
    reservation_unit = ReservationUnitFactory.create(name="foo")
    ReservationUnitFactory.create(name="foo bar")

    ReservationUnit.objects.update_search_vectors()

    query = reservation_units_query(text_search="foo", unit=reservation_unit.unit.pk)
    response = graphql(query)

    assert response.has_errors is False, response
    assert len(response.edges) == 1, response
    assert response.node(0) == {"pk": reservation_unit.pk}


def test_reservation_unit__filter__by_text_search__unauthenticated_user(graphql: GraphQLClient) -> None:
    # Django translations are inactive during testing, so `get_language_from_request`
    # always returns `settings.LANGUAGE_CODE`, see `django.utils.translation.trans_null.get_language_from_request`

    reservation_unit_data = SearchableData(description="Kuvaus")
    reservation_unit = ReservationUnitFactory.create(**dataclasses.asdict(reservation_unit_data))
    ReservationUnit.objects.update_search_vectors()

    query = reservation_units_query(text_search="kuvaus")
    response = graphql(query)

    assert response.has_errors is False, response
    assert len(response.edges) == 1, response
    assert response.node(0) == {"pk": reservation_unit.pk}


# ── Search vector updates ──


def test_reservation_unit__filter__by_text_search__unit_name_changed(
    graphql: GraphQLClient, settings: Settings, django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks
) -> None:
    settings.UPDATE_SEARCH_VECTORS = True

    reservation_unit = ReservationUnitFactory.create()

    unit = reservation_unit.unit
    unit.name = "Zyxquar"
    unit.name_fi = "Zyxquar"
    with django_capture_on_commit_callbacks(execute=True):
        unit.save()

    query = reservation_units_query(text_search="zyxquar")
    response = graphql(query)

    assert response.has_errors is False, response
    assert len(response.edges) == 1, response
    assert response.node(0) == {"pk": reservation_unit.pk}


def test_reservation_unit__filter__by_text_search__space_added(
    graphql: GraphQLClient, settings: Settings, django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks
) -> None:
    settings.UPDATE_SEARCH_VECTORS = True

    reservation_unit = ReservationUnitFactory.create()
    space = SpaceFactory.create(name="Zyxquar")
    with django_capture_on_commit_callbacks(execute=True):
        reservation_unit.spaces.add(space)

    query = reservation_units_query(text_search="zyxquar")
    response = graphql(query)

    assert response.has_errors is False, response
    assert len(response.edges) == 1, response
    assert response.node(0) == {"pk": reservation_unit.pk}


def test_reservation_unit__filter__by_text_search__resource_added(
    graphql: GraphQLClient, settings: Settings, django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks
) -> None:
    settings.UPDATE_SEARCH_VECTORS = True

    reservation_unit = ReservationUnitFactory.create()
    resource = ResourceFactory.create(name="Zyxquar")
    with django_capture_on_commit_callbacks(execute=True):
        reservation_unit.resources.add(resource)

    query = reservation_units_query(text_search="zyxquar")
    response = graphql(query)

    assert response.has_errors is False, response
    assert len(response.edges) == 1, response
    assert response.node(0) == {"pk": reservation_unit.pk}


def test_reservation_unit__filter__by_text_search__intended_use_added(
    graphql: GraphQLClient, settings: Settings, django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks
) -> None:
    settings.UPDATE_SEARCH_VECTORS = True

    reservation_unit = ReservationUnitFactory.create()
    intended_use = IntendedUseFactory.create(name="Zyxquar")
    with django_capture_on_commit_callbacks(execute=True):
        reservation_unit.intended_uses.add(intended_use)

    query = reservation_units_query(text_search="zyxquar")
    response = graphql(query)

    assert response.has_errors is False, response
    assert len(response.edges) == 1, response
    assert response.node(0) == {"pk": reservation_unit.pk}


def test_reservation_unit__filter__by_text_search__equipment_added(
    graphql: GraphQLClient, settings: Settings, django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks
) -> None:
    settings.UPDATE_SEARCH_VECTORS = True

    reservation_unit = ReservationUnitFactory.create()
    equipment = EquipmentFactory.create(name="Zyxquar")
    with django_capture_on_commit_callbacks(execute=True):
        reservation_unit.equipments.add(equipment)

    query = reservation_units_query(text_search="zyxquar")
    response = graphql(query)

    assert response.has_errors is False, response
    assert len(response.edges) == 1, response
    assert response.node(0) == {"pk": reservation_unit.pk}


def test_reservation_unit__filter__by_text_search__search_vectors_not_updated_before_commit(
    graphql: GraphQLClient, settings: Settings, django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks
) -> None:
    settings.UPDATE_SEARCH_VECTORS = True

    reservation_unit = ReservationUnitFactory.create()
    equipment = EquipmentFactory.create(name="Zyxquar")
    with django_capture_on_commit_callbacks() as callbacks:
        reservation_unit.equipments.add(equipment)

    query = reservation_units_query(text_search="zyxquar")
    response = graphql(query)

    assert response.has_errors is False, response
    assert len(response.edges) == 0, response

    for callback in callbacks:
        callback()

    response = graphql(query)

    assert response.has_errors is False, response
    assert len(response.edges) == 1, response
    assert response.node(0) == {"pk": reservation_unit.pk}
