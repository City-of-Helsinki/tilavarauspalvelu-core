import datetime
from typing import Self, TypeVar

from django.conf import settings
from django.contrib.auth.models import UserManager as DjangoUserManager
from django.db import models

from tilavarauspalvelu.constants import ANONYMIZED_FIRST_NAME, ANONYMIZED_LAST_NAME, ANONYMIZED_USER_USERNAME
from tilavarauspalvelu.enums import ReservationNotification
from tilavarauspalvelu.models import GeneralRole, UnitRole, User
from tilavarauspalvelu.models._base import ModelManager, ModelQuerySet
from utils.date_utils import local_date
from utils.mixins import SerializableModelManagerMixin

__all__ = [
    "UserManager",
    "UserQuerySet",
]


_TModel_co = TypeVar("_TModel_co", bound=User, covariant=True, default=User)
_TRow_co = TypeVar("_TRow_co", covariant=True, default=User)


class UserQuerySet(ModelQuerySet[_TModel_co, _TRow_co]):
    def with_active_roles(self) -> Self:
        """
        Prefetch the users' active general roles and active unit roles (with their units and unit groups)
        so that permission checks for multiple users don't require additional queries per user.
        """
        return self.prefetch_related(
            models.Prefetch(
                "general_roles",
                queryset=GeneralRole.objects.filter(is_role_active=True).order_by("pk"),
                to_attr="prefetched_active_general_roles",
            ),
            models.Prefetch(
                "unit_roles",
                queryset=(
                    UnitRole.objects.filter(is_role_active=True).prefetch_related("units", "unit_groups").order_by("pk")
                ),
                to_attr="prefetched_active_unit_roles",
            ),
        )

    def remove_old_superuser_and_staff_permissions(self) -> None:
        """Remove superuser and staff permissions from inactive users."""
        self.should_deactivate_permissions().update(is_staff=False, is_superuser=False)

    def should_deactivate_permissions(self, in_days: int = 0) -> Self:
        """
        Which users' permissions should be deactivated due to inactivity.

        :param in_days: How many days is it until the permissions should be deactivated?

        """
        cutoff = (
            local_date()
            + datetime.timedelta(days=in_days)
            - datetime.timedelta(days=settings.PERMISSIONS_VALID_FROM_LAST_LOGIN_DAYS)
        )

        return self.filter(
            models.Q(is_active=True)
            & (
                models.Q(is_staff=True)
                | models.Q(is_superuser=True)
                | (
                    models.Q(general_roles__isnull=False)  #
                    & models.Q(general_roles__is_role_active=True)
                )
                | (
                    models.Q(unit_roles__isnull=False)  #
                    & models.Q(unit_roles__is_role_active=True)
                )
            )
            & models.Q(last_login__date__lt=cutoff)
        )

    def anonymize_inactive_users(self: UserQuerySet) -> None:
        """Anonymize users who haven't logged in in a while and haven't been anonymized yet."""
        for user in self.should_anonymize_users():
            if user.actions.can_anonymize():
                user.actions.anonymize()

    def should_anonymize_users(self, in_days: int = 0) -> Self:
        """
        Which users should be anonymized due to inactivity (and aren't already anonymized).

        :param in_days: How many days is it until the anonymization happens?
        """
        cutoff = (
            local_date()
            + datetime.timedelta(days=in_days)
            - datetime.timedelta(days=settings.ANONYMIZE_USER_IF_LAST_LOGIN_IS_OLDER_THAN_DAYS)
        )

        # All users who haven't logged in in a while but haven't been anonymized yet.
        # If user doesn't have a last login, we use the date they joined the system.
        return (
            self
            .exclude(
                first_name=ANONYMIZED_FIRST_NAME,
                last_name=ANONYMIZED_LAST_NAME,
            )
            .alias(
                inactive_date=models.Case(
                    models.When(
                        models.Q(last_login=None),
                        then=models.F("date_joined__date"),
                    ),
                    default=models.F("last_login__date"),
                ),
            )
            .filter(inactive_date__lt=cutoff)
        )


class UserManager(DjangoUserManager, ModelManager[User, UserQuerySet]):
    use_in_migrations = True

    def get_anonymized_user(self) -> User:
        """See `ANONYMIZED_USER_USERNAME`."""
        user, _ = self.get_or_create(
            username=ANONYMIZED_USER_USERNAME,
            defaults={
                "first_name": ANONYMIZED_FIRST_NAME,
                "last_name": ANONYMIZED_LAST_NAME,
                "email": "",
                "is_active": False,
                "reservation_notification": ReservationNotification.NONE,
            },
        )
        return user


class ProfileUserManager(SerializableModelManagerMixin, UserManager): ...
