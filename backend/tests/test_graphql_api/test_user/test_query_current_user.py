import operator
from typing import TYPE_CHECKING

import pytest
from requests import Timeout
from requests.sessions import Session

from tilavarauspalvelu.enums import UserRoleChoice
from tilavarauspalvelu.integrations.helsinki_profile.clients import HelsinkiProfileClient

from tests.factories import GeneralRoleFactory, UnitFactory, UnitGroupFactory, UnitRoleFactory, UserFactory
from tests.helpers import as_mock, patch_method

from .helpers import current_user_query

if TYPE_CHECKING:
    from tests.helpers import GraphQLClient

# Applied to all tests
pytestmark = [
    pytest.mark.django_db,
]


@patch_method(HelsinkiProfileClient.ensure_token_valid)
def test_query_current_user__all_fields(graphql: GraphQLClient) -> None:
    # given:
    # - There is a user in the system
    # - That user is using the system
    user = UserFactory.create()
    graphql.force_login(user)

    fields = """
        pk
        uuid
        firstName
        lastName
        email
        dateOfBirth
        isAdAuthenticated
        isStronglyAuthenticated
        isSuperuser
        reservationNotification
        generalRoles {
            role
        }
        unitRoles {
            role
        }
    """

    # when:
    # - User tries to search for current user with all fields
    response = graphql(current_user_query(fields=fields))

    # then:
    # - The response contains the expected data
    assert response.has_errors is False, response
    assert user.date_of_birth is not None
    assert response.first_query_object == {
        "pk": user.pk,
        "uuid": str(user.uuid),
        "firstName": user.first_name,
        "lastName": user.last_name,
        "email": user.email,
        "dateOfBirth": user.date_of_birth.isoformat(),
        "isAdAuthenticated": False,
        "isStronglyAuthenticated": False,
        "isSuperuser": False,
        "reservationNotification": None,
        "generalRoles": [],
        "unitRoles": [],
    }

    assert as_mock(HelsinkiProfileClient.ensure_token_valid).call_count == 1


# ── Token refresh timeout ──


@patch_method(Session.request, side_effect=Timeout())
def test_query_current_user__tunnistamo_timeout__returns_current_user(graphql: GraphQLClient) -> None:
    user = UserFactory.create_profile_user()
    graphql.force_login(user)

    response = graphql(current_user_query(fields="pk"))

    assert response.has_errors is False, response
    assert response.first_query_object == {"pk": user.pk}


@patch_method(HelsinkiProfileClient.ensure_token_valid)
def test_query_current_user__unauthenticated(graphql: GraphQLClient) -> None:
    # given:
    # - An anonymous user is using the system

    fields = """
        pk
        uuid
        firstName
        lastName
        email
        dateOfBirth
        isAdAuthenticated
        isStronglyAuthenticated
        isSuperuser
        reservationNotification
        generalRoles {
            role
        }
        unitRoles {
            role
        }
    """

    # when:
    # - User tries to search for current user with all fields
    response = graphql(current_user_query(fields=fields))

    # then:
    # - The response contains the expected data
    assert response.has_errors is False, response.errors
    assert response.first_query_object is None


@patch_method(HelsinkiProfileClient.ensure_token_valid)
def test_query_current_user__general_roles(graphql: GraphQLClient) -> None:
    # given:
    # - There is a general admin in the system
    # - That admin is using the system
    user = UserFactory.create_with_general_role()
    general_role = user.general_roles.get()
    graphql.force_login(user)

    fields = """
        pk
        generalRoles {
            role
            assigner {
                firstName
                lastName
            }
            createdAt
            updatedAt
            permissions
        }
    """

    # when:
    # - User tries to search for current user general permissions
    response = graphql(current_user_query(fields=fields))

    # then:
    # - The response contains the expected data
    assert response.has_errors is False, response
    assert response.first_query_object == {
        "pk": user.pk,
        "generalRoles": [
            {
                "role": general_role.role,
                "assigner": None,
                "createdAt": general_role.created_at.isoformat(),
                "updatedAt": general_role.updated_at.isoformat(),
                "permissions": [
                    "CAN_CREATE_STAFF_RESERVATIONS",
                    "CAN_MANAGE_APPLICATIONS",
                    "CAN_MANAGE_NOTIFICATIONS",
                    "CAN_MANAGE_RESERVATIONS",
                    "CAN_MANAGE_RESERVATION_RELATED_DATA",
                    "CAN_MANAGE_RESERVATION_UNITS",
                    "CAN_VIEW_APPLICATIONS",
                    "CAN_VIEW_RESERVATIONS",
                    "CAN_VIEW_USERS",
                ],
            },
        ],
    }


@patch_method(HelsinkiProfileClient.ensure_token_valid)
def test_query_current_user__general_roles__permissions_are_for_each_role(graphql: GraphQLClient) -> None:
    user = UserFactory.create()
    GeneralRoleFactory.create(user=user, role=UserRoleChoice.RESERVER)
    GeneralRoleFactory.create(user=user, role=UserRoleChoice.NOTIFICATION_MANAGER)
    graphql.force_login(user)

    fields = """
        generalRoles {
            role
            permissions
        }
    """

    response = graphql(current_user_query(fields=fields))

    assert response.has_errors is False, response.errors

    general_roles = sorted(response.first_query_object["generalRoles"], key=operator.itemgetter("role"))
    assert general_roles == [
        {"role": "NOTIFICATION_MANAGER", "permissions": ["CAN_MANAGE_NOTIFICATIONS"]},
        {"role": "RESERVER", "permissions": ["CAN_CREATE_STAFF_RESERVATIONS"]},
    ]


@patch_method(HelsinkiProfileClient.ensure_token_valid)
def test_query_current_user__unit_admin(graphql: GraphQLClient) -> None:
    # given:
    # - There is a unit in the system
    # - There is a unit admin for that unit in the system
    # - That admin is using the system
    unit = UnitFactory.create()
    user = UserFactory.create_with_unit_role(units=[unit])
    unit_role = user.unit_roles.get()
    graphql.force_login(user)

    fields = """
        pk
        unitRoles {
            role
            units {
                pk
            }
            unitGroups {
                pk
            }
            assigner {
                firstName
                lastName
            }
            createdAt
            updatedAt
            permissions
        }
    """

    # when:
    # - User tries to search for current user unit permissions
    response = graphql(current_user_query(fields=fields))

    # then:
    # - The response contains the expected data
    assert response.has_errors is False, response
    assert response.first_query_object == {
        "pk": user.pk,
        "unitRoles": [
            {
                "role": unit_role.role,
                "units": [
                    {
                        "pk": unit.pk,
                    }
                ],
                "unitGroups": [],
                "assigner": None,
                "createdAt": unit_role.created_at.isoformat(),
                "updatedAt": unit_role.updated_at.isoformat(),
                "permissions": [
                    "CAN_CREATE_STAFF_RESERVATIONS",
                    "CAN_MANAGE_APPLICATIONS",
                    "CAN_MANAGE_NOTIFICATIONS",
                    "CAN_MANAGE_RESERVATIONS",
                    "CAN_MANAGE_RESERVATION_RELATED_DATA",
                    "CAN_MANAGE_RESERVATION_UNITS",
                    "CAN_VIEW_APPLICATIONS",
                    "CAN_VIEW_RESERVATIONS",
                    "CAN_VIEW_USERS",
                ],
            },
        ],
    }


@patch_method(HelsinkiProfileClient.ensure_token_valid)
def test_query_current_user__unit_admin__unit_group(graphql: GraphQLClient) -> None:
    unit = UnitFactory.create()
    unit_group = UnitGroupFactory.create(units=[unit])

    user = UserFactory.create_with_unit_role(unit_groups=[unit_group])
    unit_role = user.unit_roles.get()
    graphql.force_login(user)

    fields = """
        pk
        unitRoles {
            role
            units {
                pk
            }
            unitGroups {
                pk
            }
            assigner {
                firstName
                lastName
            }
            createdAt
            updatedAt
            permissions
        }
    """

    response = graphql(current_user_query(fields=fields))

    assert response.has_errors is False, response
    assert response.first_query_object == {
        "pk": user.pk,
        "unitRoles": [
            {
                "role": unit_role.role,
                "units": [],
                "unitGroups": [
                    {
                        "pk": unit_group.pk,
                    },
                ],
                "assigner": None,
                "createdAt": unit_role.created_at.isoformat(),
                "updatedAt": unit_role.updated_at.isoformat(),
                "permissions": [
                    "CAN_CREATE_STAFF_RESERVATIONS",
                    "CAN_MANAGE_APPLICATIONS",
                    "CAN_MANAGE_NOTIFICATIONS",
                    "CAN_MANAGE_RESERVATIONS",
                    "CAN_MANAGE_RESERVATION_RELATED_DATA",
                    "CAN_MANAGE_RESERVATION_UNITS",
                    "CAN_VIEW_APPLICATIONS",
                    "CAN_VIEW_RESERVATIONS",
                    "CAN_VIEW_USERS",
                ],
            },
        ],
    }


@patch_method(HelsinkiProfileClient.ensure_token_valid)
def test_query_current_user__unit_admin__multiple_roles(graphql: GraphQLClient) -> None:
    unit_1 = UnitFactory.create()
    unit_2 = UnitFactory.create()
    unit_3 = UnitFactory.create()
    unit_group = UnitGroupFactory.create(units=[unit_2, unit_3])

    user = UserFactory.create()

    UnitRoleFactory.create(user=user, role=UserRoleChoice.RESERVER, units=[unit_1])
    UnitRoleFactory.create(user=user, role=UserRoleChoice.VIEWER, units=[unit_1, unit_2])
    UnitRoleFactory.create(user=user, role=UserRoleChoice.HANDLER, units=[unit_2])
    UnitRoleFactory.create(user=user, role=UserRoleChoice.HANDLER, unit_groups=[unit_group])

    graphql.force_login(user)

    fields = """
        pk
        unitRoles {
            role
            units {
                pk
            }
            unitGroups {
                pk
            }
            permissions
        }
    """

    response = graphql(current_user_query(fields=fields))

    assert response.has_errors is False, response
    assert response.first_query_object == {
        "pk": user.pk,
        "unitRoles": [
            {
                "role": "RESERVER",
                "units": [
                    {"pk": unit_1.pk},
                ],
                "unitGroups": [],
                "permissions": [
                    "CAN_CREATE_STAFF_RESERVATIONS",
                ],
            },
            {
                "role": "VIEWER",
                "units": [
                    {"pk": unit_1.pk},
                    {"pk": unit_2.pk},
                ],
                "unitGroups": [],
                "permissions": [
                    "CAN_VIEW_RESERVATIONS",
                ],
            },
            {
                "role": "HANDLER",
                "units": [
                    {"pk": unit_2.pk},
                ],
                "unitGroups": [
                    {"pk": unit_group.pk},
                ],
                "permissions": [
                    "CAN_CREATE_STAFF_RESERVATIONS",
                    "CAN_MANAGE_APPLICATIONS",
                    "CAN_MANAGE_RESERVATIONS",
                    "CAN_VIEW_APPLICATIONS",
                    "CAN_VIEW_RESERVATIONS",
                ],
            },
        ],
    }


@patch_method(HelsinkiProfileClient.ensure_token_valid)
def test_query_current_user__inactive_general_roles(graphql: GraphQLClient) -> None:
    user = UserFactory.create()

    general_role = GeneralRoleFactory.create(user=user, role=UserRoleChoice.RESERVER)
    GeneralRoleFactory.create(user=user, role=UserRoleChoice.VIEWER, is_role_active=False)

    graphql.force_login(user)

    fields = """
        pk
        generalRoles {
            role
            permissions
        }
    """

    response = graphql(current_user_query(fields=fields))

    assert response.has_errors is False, response
    assert response.first_query_object == {
        "pk": user.pk,
        "generalRoles": [
            {
                "role": general_role.role,
                "permissions": [
                    "CAN_CREATE_STAFF_RESERVATIONS",
                ],
            },
        ],
    }


@patch_method(HelsinkiProfileClient.ensure_token_valid)
def test_query_current_user__inactive_unit_roles(graphql: GraphQLClient) -> None:
    unit_1 = UnitFactory.create()
    unit_2 = UnitFactory.create()

    user = UserFactory.create()

    unit_role = UnitRoleFactory.create(user=user, role=UserRoleChoice.RESERVER, units=[unit_1])
    UnitRoleFactory.create(user=user, role=UserRoleChoice.VIEWER, units=[unit_2], is_role_active=False)

    graphql.force_login(user)

    fields = """
        pk
        unitRoles {
            role
            units {
                pk
            }
            permissions
        }
    """

    response = graphql(current_user_query(fields=fields))

    assert response.has_errors is False, response
    assert response.first_query_object == {
        "pk": user.pk,
        "unitRoles": [
            {
                "role": unit_role.role,
                "units": [
                    {"pk": unit_1.pk},
                ],
                "permissions": [
                    "CAN_CREATE_STAFF_RESERVATIONS",
                ],
            },
        ],
    }


@patch_method(HelsinkiProfileClient.ensure_token_valid)
def test_query_current_user__reservation_notification(graphql: GraphQLClient) -> None:
    # given:
    # - There is a superuser user in the system
    # - That user is using the system
    user = UserFactory.create_superuser()
    graphql.force_login(user)

    fields = """
        pk
        reservationNotification
    """

    # when:
    # - User tries to search for current user reservation notification
    response = graphql(current_user_query(fields=fields))

    # then:
    # - The response contains reservation notification because the user has staff permissions
    assert response.has_errors is False, response
    assert response.first_query_object == {
        "pk": user.pk,
        "reservationNotification": user.reservation_notification.value.upper(),
    }


@patch_method(HelsinkiProfileClient.ensure_token_valid)
def test_query_current_user__reservation_notification__hidden_for_non_staff(graphql: GraphQLClient) -> None:
    # given:
    # - There is a regular user in the system
    # - That user is using the system
    user = UserFactory.create()
    graphql.force_login(user)

    fields = """
        pk
        reservationNotification
    """

    # when:
    # - User tries to search for current user reservation notification
    response = graphql(current_user_query(fields=fields))

    # then:
    # - The response does not contain reservation notification because the user does not have staff permissions
    assert response.has_errors is False, response
    assert response.first_query_object == {
        "pk": user.pk,
        "reservationNotification": None,
    }


@patch_method(HelsinkiProfileClient.ensure_token_valid)
def test_query_current_user__ad_login(graphql: GraphQLClient) -> None:
    # given:
    # - There is a user logged in with azure ad
    # - That user is using the system
    user = UserFactory.create_ad_user()
    graphql.force_login(user)

    fields = """
        pk
        isAdAuthenticated
        isStronglyAuthenticated
    """

    # when:
    # - User tries to search for current user auth state info
    response = graphql(current_user_query(fields=fields))

    # then:
    # - The response contains expected info on auth state
    assert response.has_errors is False, response
    assert response.first_query_object == {
        "pk": user.pk,
        "isAdAuthenticated": True,
        "isStronglyAuthenticated": False,
    }


@patch_method(HelsinkiProfileClient.ensure_token_valid)
def test_query_current_user__suomi_fi_login(graphql: GraphQLClient) -> None:
    # given:
    # - There is a user logged in with azure ad
    # - That user is using the system
    user = UserFactory.create_profile_user()
    graphql.force_login(user)

    fields = """
        pk
        isAdAuthenticated
        isStronglyAuthenticated
    """

    # when:
    # - User tries to search for current user auth state info
    response = graphql(current_user_query(fields=fields))

    # then:
    # - The response contains expected info on auth state
    assert response.has_errors is False, response
    assert response.first_query_object == {
        "pk": user.pk,
        "isAdAuthenticated": False,
        "isStronglyAuthenticated": True,
    }
