from django.contrib.auth.models import Group, Permission

from tilavarauspalvelu.enums import UserRoleChoice
from tilavarauspalvelu.models import Unit, UnitGroup, User

from tests.factories import GeneralRoleFactory, UnitGroupFactory, UnitRoleFactory

from .utils import with_logs


@with_logs
def _set_user_group_permissions() -> None:
    group = Group.objects.get_or_create(name="ALL")[0]
    group.permissions.add(*Permission.objects.all())
    for user in User.objects.exclude(username="customer"):
        user.groups.add(group)


@with_logs
def _set_user_roles() -> None:
    admin = User.objects.get(username="tvp")
    users = User.objects.exclude(username__in=["tvp", "customer"]).all()
    units = list(Unit.objects.all())
    unit_groups = list(UnitGroup.objects.all())

    for user in users:
        kind, role_name = user.last_name.split("-")
        user_role = UserRoleChoice(role_name)

        if kind == "Unit":
            UnitRoleFactory.create(
                user=user,
                role=user_role,
                assigner=admin,
                units=units,
                unit_groups=unit_groups,
            )

        elif kind == "General":
            GeneralRoleFactory.create(
                user=user,
                role=user_role,
                assigner=admin,
            )

        else:
            msg = f"Unknown role kind: {kind}"
            raise RuntimeError(msg)


@with_logs
def _create_unit_groups() -> list[UnitGroup]:
    units = list(Unit.objects.all())

    unit_group_1 = UnitGroupFactory.create()
    unit_group_2 = UnitGroupFactory.create()

    # Add half of the units to the first group, the other half to the second group
    unit_group_1.units.add(*units[: len(units) // 2])
    unit_group_2.units.add(*units[len(units) // 2 :])

    archived_unit_group = UnitGroupFactory.create(is_archived=True)
    archived_unit_group.units.add(*units[:1])

    return [unit_group_1, unit_group_2]
