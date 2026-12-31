import datetime
from typing import TYPE_CHECKING

import pytest

from tilavarauspalvelu.enums import UserRoleChoice

from tests.factories import ADGroupFactory, UnitFactory, UnitRoleFactory, UserFactory
from tests.helpers import freeze_time

if TYPE_CHECKING:
    from pytest_django import DjangoAssertNumQueries, Settings

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


def test_user_actions__get_ad_group_roles__single() -> None:
    unit = UnitFactory.create(tprek_id="123", allow_permissions_from_ad_groups=True)
    user = UserFactory.create(ad_groups__name="oodi__varaamo__handler__123")
    roles = user.actions.get_ad_group_roles()

    assert roles == {UserRoleChoice.HANDLER: {unit.id}}


def test_user_actions__get_ad_group_roles__single__prefix_has_underscore() -> None:
    unit = UnitFactory.create(tprek_id="123", allow_permissions_from_ad_groups=True)
    user = UserFactory.create(ad_groups__name="oodi_new__varaamo__handler__123")
    roles = user.actions.get_ad_group_roles()

    assert roles == {UserRoleChoice.HANDLER: {unit.id}}


def test_user_actions__get_ad_group_roles__multiple() -> None:
    unit_1 = UnitFactory.create(tprek_id="123", allow_permissions_from_ad_groups=True)
    unit_2 = UnitFactory.create(tprek_id="456", allow_permissions_from_ad_groups=True)
    ad_group_1 = ADGroupFactory.create(name="oodi__varaamo__handler__123")
    ad_group_2 = ADGroupFactory.create(name="oodi__varaamo__reserver__456")
    user = UserFactory.create(ad_groups=[ad_group_1, ad_group_2])
    roles = user.actions.get_ad_group_roles()

    assert roles == {UserRoleChoice.HANDLER: {unit_1.id}, UserRoleChoice.RESERVER: {unit_2.id}}


def test_user_actions__get_ad_group_roles__multiple__one_query_for_units(
    django_assert_num_queries: DjangoAssertNumQueries,
) -> None:
    unit_1 = UnitFactory.create(tprek_id="123", allow_permissions_from_ad_groups=True)
    unit_2 = UnitFactory.create(tprek_id="456", allow_permissions_from_ad_groups=True)
    ad_group_1 = ADGroupFactory.create(name="oodi__varaamo__handler__123")
    ad_group_2 = ADGroupFactory.create(name="oodi__varaamo__reserver__456")
    user = UserFactory.create(ad_groups=[ad_group_1, ad_group_2])

    # 1 query for the AD groups
    # 1 query for the units
    with django_assert_num_queries(2):
        roles = user.actions.get_ad_group_roles()

    assert roles == {UserRoleChoice.HANDLER: {unit_1.id}, UserRoleChoice.RESERVER: {unit_2.id}}


def test_user_actions__get_ad_group_roles__multiple__same_unit() -> None:
    unit = UnitFactory.create(tprek_id="123", allow_permissions_from_ad_groups=True)
    ad_group_1 = ADGroupFactory.create(name="oodi__varaamo__handler__123")
    ad_group_2 = ADGroupFactory.create(name="oodi__varaamo__reserver__123")
    user = UserFactory.create(ad_groups=[ad_group_1, ad_group_2])
    roles = user.actions.get_ad_group_roles()

    assert roles == {UserRoleChoice.HANDLER: {unit.id}, UserRoleChoice.RESERVER: {unit.id}}


def test_user_actions__get_ad_group_roles__multiple__same_role() -> None:
    unit_1 = UnitFactory.create(tprek_id="123", allow_permissions_from_ad_groups=True)
    unit_2 = UnitFactory.create(tprek_id="456", allow_permissions_from_ad_groups=True)
    ad_group_1 = ADGroupFactory.create(name="oodi__varaamo__handler__123")
    ad_group_2 = ADGroupFactory.create(name="oodi__varaamo__handler__456")
    user = UserFactory.create(ad_groups=[ad_group_1, ad_group_2])
    roles = user.actions.get_ad_group_roles()

    assert roles == {UserRoleChoice.HANDLER: {unit_1.id, unit_2.id}}


def test_user_actions__get_ad_group_roles__multiple_roles_in_same_ad_group() -> None:
    unit = UnitFactory.create(tprek_id="123", allow_permissions_from_ad_groups=True)
    user = UserFactory.create(ad_groups__name="oodi__varaamo__handler__reserver__123")
    roles = user.actions.get_ad_group_roles()

    assert roles == {UserRoleChoice.HANDLER: {unit.id}, UserRoleChoice.RESERVER: {unit.id}}


def test_user_actions__get_ad_group_roles__no_ad_groups() -> None:
    user = UserFactory.create()
    roles = user.actions.get_ad_group_roles()

    assert roles == {}


def test_user_actions__get_ad_group_roles__ad_group_doesnt_match() -> None:
    user = UserFactory.create(ad_groups__name="foo")
    roles = user.actions.get_ad_group_roles()

    assert roles == {}


def test_user_actions__get_ad_group_roles__ad_group_doesnt_match__no_prefix() -> None:
    UnitFactory.create(tprek_id="123", allow_permissions_from_ad_groups=True)
    user = UserFactory.create(ad_groups__name="varaamo__handler__123")
    roles = user.actions.get_ad_group_roles()

    assert roles == {}


def test_user_actions__get_ad_group_roles__ad_group_doesnt_match__no_tprek_id() -> None:
    UnitFactory.create(tprek_id="123", allow_permissions_from_ad_groups=True)
    user = UserFactory.create(ad_groups__name="oodi__varaamo__admin")
    roles = user.actions.get_ad_group_roles()

    assert roles == {}


def test_user_actions__get_ad_group_roles__ad_group_doesnt_match__no_role() -> None:
    UnitFactory.create(tprek_id="123", allow_permissions_from_ad_groups=True)
    user = UserFactory.create(ad_groups__name="oodi__varaamo__123")
    roles = user.actions.get_ad_group_roles()

    assert roles == {}


def test_user_actions__get_ad_group_roles__ad_group_doesnt_match__unknown_role() -> None:
    UnitFactory.create(tprek_id="123", allow_permissions_from_ad_groups=True)
    user = UserFactory.create(ad_groups__name="oodi__varaamo__new__123")
    roles = user.actions.get_ad_group_roles()

    assert roles == {}


def test_user_actions__get_ad_group_roles__ad_group_doesnt_match__skip_unknown_role() -> None:
    unit = UnitFactory.create(tprek_id="123", allow_permissions_from_ad_groups=True)
    user = UserFactory.create(ad_groups__name="oodi__varaamo__handler__new__123")
    roles = user.actions.get_ad_group_roles()

    assert roles == {UserRoleChoice.HANDLER: {unit.id}}


def test_user_actions__get_ad_group_roles__ad_group_doesnt_match__unknown_unit() -> None:
    UnitFactory.create(tprek_id="123", allow_permissions_from_ad_groups=True)
    user = UserFactory.create(ad_groups__name="oodi__varaamo__handler__456")
    roles = user.actions.get_ad_group_roles()

    assert roles == {}


def test_user_actions__get_ad_group_roles__ad_group_doesnt_match__dont_allow_permissions_from_ad_groups() -> None:
    UnitFactory.create(tprek_id="123", allow_permissions_from_ad_groups=False)
    user = UserFactory.create(ad_groups__name="oodi__varaamo__handler__123")
    roles = user.actions.get_ad_group_roles()

    assert roles == {}


def test_user_actions__get_ad_group_roles__fake_superuser_ad_groups(settings: Settings) -> None:
    settings.FAKE_SUPERUSER_AD_GROUPS = ["oodi__varaamo__handler__123"]

    unit = UnitFactory.create(tprek_id="123", allow_permissions_from_ad_groups=True)
    user = UserFactory.create(is_superuser=True)
    roles = user.actions.get_ad_group_roles()

    assert roles == {UserRoleChoice.HANDLER: {unit.id}}


def test_user_actions__get_ad_group_roles__fake_superuser_ad_groups__not_superuser(settings: Settings) -> None:
    settings.FAKE_SUPERUSER_AD_GROUPS = ["oodi__varaamo__handler__123"]

    UnitFactory.create(tprek_id="123", allow_permissions_from_ad_groups=True)
    user = UserFactory.create()
    roles = user.actions.get_ad_group_roles()

    assert roles == {}


def test_user_actions__update_unit_roles_from_ad_groups__add_new_role() -> None:
    unit = UnitFactory.create(tprek_id="123", allow_permissions_from_ad_groups=True)
    user = UserFactory.create(ad_groups__name="oodi__varaamo__handler__123")

    user.actions.update_unit_roles_from_ad_groups()

    unit_roles = list(user.unit_roles.all())

    assert len(unit_roles) == 1
    assert unit_roles[0].role == UserRoleChoice.HANDLER
    assert unit_roles[0].units.get() == unit


def test_user_actions__update_unit_roles_from_ad_groups__remove_old_role() -> None:
    unit = UnitFactory.create(tprek_id="123", allow_permissions_from_ad_groups=True)
    user = UserFactory.create()

    UnitRoleFactory.create(user=user, role=UserRoleChoice.ADMIN, units=[unit], is_from_ad_group=True)

    assert user.unit_roles.count() == 1

    user.actions.update_unit_roles_from_ad_groups()

    assert user.unit_roles.count() == 0


def test_user_actions__update_unit_roles_from_ad_groups__add_new_and_remove_old_role() -> None:
    unit_1 = UnitFactory.create(tprek_id="123", allow_permissions_from_ad_groups=True)
    unit_2 = UnitFactory.create(tprek_id="456", allow_permissions_from_ad_groups=True)
    user = UserFactory.create(ad_groups__name="oodi__varaamo__handler__123")

    UnitRoleFactory.create(user=user, role=UserRoleChoice.HANDLER, units=[unit_2], is_from_ad_group=True)

    user.actions.update_unit_roles_from_ad_groups()

    unit_roles = list(user.unit_roles.all())
    assert len(unit_roles) == 1
    assert unit_roles[0].role == UserRoleChoice.HANDLER
    assert unit_roles[0].units.get() == unit_1


def test_user_actions__update_unit_roles_from_ad_groups__add_new_unit() -> None:
    unit_1 = UnitFactory.create(tprek_id="123", allow_permissions_from_ad_groups=True)
    unit_2 = UnitFactory.create(tprek_id="456", allow_permissions_from_ad_groups=True)
    ad_group_1 = ADGroupFactory.create(name="oodi__varaamo__handler__123")
    ad_group_2 = ADGroupFactory.create(name="oodi__varaamo__handler__456")
    user = UserFactory.create(ad_groups=[ad_group_1, ad_group_2])

    role = UnitRoleFactory.create(user=user, role=UserRoleChoice.HANDLER, units=[unit_1], is_from_ad_group=True)

    user.actions.update_unit_roles_from_ad_groups()

    unit_roles = list(user.unit_roles.all())
    assert len(unit_roles) == 1
    assert unit_roles[0] == role

    unit_roles_units = list(unit_roles[0].units.order_by("tprek_id").all())
    assert len(unit_roles_units) == 2
    assert unit_roles_units[0] == unit_1
    assert unit_roles_units[1] == unit_2


def test_user_actions__update_unit_roles_from_ad_groups__remove_existing_unit() -> None:
    unit_1 = UnitFactory.create(tprek_id="123", allow_permissions_from_ad_groups=True)
    unit_2 = UnitFactory.create(tprek_id="456", allow_permissions_from_ad_groups=True)
    user = UserFactory.create(ad_groups__name="oodi__varaamo__handler__123")

    role = UnitRoleFactory.create(user=user, role=UserRoleChoice.HANDLER, units=[unit_1, unit_2], is_from_ad_group=True)

    user.actions.update_unit_roles_from_ad_groups()

    unit_roles = list(user.unit_roles.all())
    assert len(unit_roles) == 1
    assert unit_roles[0] == role

    unit_roles_units = list(unit_roles[0].units.order_by("tprek_id").all())
    assert len(unit_roles_units) == 1
    assert unit_roles_units[0] == unit_1


def test_user_actions__update_unit_roles_from_ad_groups__dont_remove_role_if_not_added_via_ad_group() -> None:
    unit = UnitFactory.create(tprek_id="123", allow_permissions_from_ad_groups=True)
    user = UserFactory.create()

    role = UnitRoleFactory.create(user=user, role=UserRoleChoice.HANDLER, units=[unit])

    assert user.unit_roles.get() == role

    user.actions.update_unit_roles_from_ad_groups()

    assert user.unit_roles.get() == role


def test_user_actions__update_unit_roles_from_ad_groups__roles_remain_as_is() -> None:
    unit_1 = UnitFactory.create(tprek_id="123", allow_permissions_from_ad_groups=True)
    unit_2 = UnitFactory.create(tprek_id="456", allow_permissions_from_ad_groups=True)
    ad_group_1 = ADGroupFactory.create(name="oodi__varaamo__handler__123")
    ad_group_2 = ADGroupFactory.create(name="oodi__varaamo__handler__456")
    user = UserFactory.create(ad_groups=[ad_group_1, ad_group_2])

    role = UnitRoleFactory.create(user=user, role=UserRoleChoice.HANDLER, units=[unit_1, unit_2], is_from_ad_group=True)

    user.actions.update_unit_roles_from_ad_groups()

    unit_roles = list(user.unit_roles.all())
    assert len(unit_roles) == 1
    assert unit_roles[0] == role

    unit_roles_units = list(unit_roles[0].units.order_by("tprek_id").all())
    assert len(unit_roles_units) == 2
    assert unit_roles_units[0] == unit_1
    assert unit_roles_units[1] == unit_2


def test_user_actions__update_unit_roles_from_ad_groups__role_changed_units_remain() -> None:
    unit_1 = UnitFactory.create(tprek_id="123", allow_permissions_from_ad_groups=True)
    unit_2 = UnitFactory.create(tprek_id="456", allow_permissions_from_ad_groups=True)
    ad_group_1 = ADGroupFactory.create(name="oodi__varaamo__handler__123")
    ad_group_2 = ADGroupFactory.create(name="oodi__varaamo__handler__456")
    user = UserFactory.create(ad_groups=[ad_group_1, ad_group_2])

    UnitRoleFactory.create(user=user, role=UserRoleChoice.RESERVER, units=[unit_1, unit_2], is_from_ad_group=True)

    user.actions.update_unit_roles_from_ad_groups()

    unit_roles = list(user.unit_roles.all())
    assert len(unit_roles) == 1
    assert unit_roles[0].role == UserRoleChoice.HANDLER

    unit_roles_units = list(unit_roles[0].units.order_by("tprek_id").all())
    assert len(unit_roles_units) == 2
    assert unit_roles_units[0] == unit_1
    assert unit_roles_units[1] == unit_2


def test_user_actions__update_unit_roles_from_ad_groups__ad_roles_no_longer_allowed() -> None:
    unit = UnitFactory.create(tprek_id="123", allow_permissions_from_ad_groups=False)
    user = UserFactory.create(ad_groups__name="oodi__varaamo__handler__123")

    UnitRoleFactory.create(user=user, role=UserRoleChoice.HANDLER, units=[unit], is_from_ad_group=True)

    user.actions.update_unit_roles_from_ad_groups()

    unit_roles = list(user.unit_roles.all())
    assert len(unit_roles) == 0


# ── Age ──


@pytest.mark.parametrize(
    ("date_of_birth", "today", "expected"),
    [
        (datetime.date(2008, 6, 15), "2026-06-14", 17),
        (datetime.date(2008, 6, 15), "2026-06-15", 18),
        (datetime.date(2008, 2, 29), "2026-02-27", 17),
        (datetime.date(2008, 2, 29), "2026-02-28", 18),
    ],
)
def test_user_actions__user_age(date_of_birth: datetime.date, today: str, expected: int) -> None:
    user = UserFactory.build(date_of_birth=date_of_birth)

    with freeze_time(f"{today}T12:00:00+03:00"):
        assert user.actions.user_age == expected
