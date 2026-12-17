import uuid
from functools import cached_property
from typing import TYPE_CHECKING, ClassVar, Literal

from django.conf import settings
from django.contrib.auth.models import AnonymousUser
from django.db import models
from django.db.models.fields.json import KeyTextTransform
from django.utils.translation import gettext_lazy as _
from helusers.models import AbstractUser
from lazy_managers import LazyModelAttribute, LazyModelManager
from lookup_property import lookup_property
from social_django.models import UserSocialAuth

from tilavarauspalvelu.dataclasses import IDToken
from tilavarauspalvelu.enums import Language, ReservationNotification, UserRoleChoice
from tilavarauspalvelu.services.permission_resolver import PermissionResolver
from utils.date_utils import DEFAULT_TIMEZONE, datetime_difference, local_datetime
from utils.fields.model import TextChoicesField
from utils.mixins import SerializableModelMixin
from utils.utils import get_jwt_payload

if TYPE_CHECKING:
    import datetime
    from collections.abc import Iterable

    from django.db.models import QuerySet
    from lazy_managers import LazyAttribute

    from tilavarauspalvelu.enums import UserPermissionChoice
    from tilavarauspalvelu.models import (
        Application,
        GeneralRole,
        PersonalInfoViewLog,
        Reservation,
        ReservationSeries,
        UnitRole,
    )
    from tilavarauspalvelu.models._base import OneToManyRelatedManager
    from tilavarauspalvelu.models.application.queryset import ApplicationQuerySet
    from tilavarauspalvelu.models.general_role.queryset import GeneralRoleQuerySet
    from tilavarauspalvelu.models.personal_info_view_log.queryset import PersonalInfoViewLogQuerySet
    from tilavarauspalvelu.models.reservation.queryset import ReservationQuerySet
    from tilavarauspalvelu.models.reservation_series.queryset import ReservationSeriesQuerySet
    from tilavarauspalvelu.models.unit_role.queryset import UnitRoleQuerySet
    from tilavarauspalvelu.typing import ExtraData

    from .actions import UserActions
    from .queryset import ProfileUserManager, UserManager
    from .validators import UserValidator


__all__ = [
    "ProfileUser",
    "ProxyUserSocialAuth",
    "User",
]


class User(AbstractUser):
    tvp_uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    preferred_language = TextChoicesField(enum=Language, default=Language.FI, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    profile_id = models.CharField(max_length=255, blank=True, default="")

    reservation_notification = TextChoicesField(
        enum=ReservationNotification,
        default=ReservationNotification.ONLY_HANDLING_REQUIRED,
    )

    sent_email_about_deactivating_permissions = models.BooleanField(default=False, blank=True)
    sent_email_about_anonymization = models.BooleanField(default=False, blank=True)

    objects: ClassVar[UserManager] = LazyModelManager.new()
    actions: LazyAttribute[UserActions] = LazyModelAttribute.new()
    validators: LazyAttribute[UserValidator] = LazyModelAttribute.new()
    permissions = PermissionResolver()

    applications: OneToManyRelatedManager[Application, ApplicationQuerySet]
    reservations: OneToManyRelatedManager[Reservation, ReservationQuerySet]
    general_roles: OneToManyRelatedManager[GeneralRole, GeneralRoleQuerySet]
    unit_roles: OneToManyRelatedManager[UnitRole, UnitRoleQuerySet]
    assigned_unit_roles: OneToManyRelatedManager[UnitRole, UnitRoleQuerySet]
    assigned_general_roles: OneToManyRelatedManager[GeneralRole, GeneralRoleQuerySet]
    reservation_series: OneToManyRelatedManager[ReservationSeries, ReservationSeriesQuerySet]
    personal_info_view_logs: OneToManyRelatedManager[PersonalInfoViewLog, PersonalInfoViewLogQuerySet]
    as_viewer_personal_info_view_logs: OneToManyRelatedManager[PersonalInfoViewLog, PersonalInfoViewLogQuerySet]
    social_auth: OneToManyRelatedManager[UserSocialAuth, QuerySet[UserSocialAuth]]

    # Caches for the 'active_*_roles' and 'active_*_permissions' properties.
    # These are not set until the property is read.
    _general_roles: list[UserRoleChoice]
    _unit_roles: dict[int, list[UserRoleChoice]]
    _unit_group_roles: dict[int, list[UserRoleChoice]]
    _general_permissions: list[UserPermissionChoice]
    _unit_permissions: dict[int, list[UserPermissionChoice]]
    _unit_group_permissions: dict[int, list[UserPermissionChoice]]

    class Meta:
        db_table = "user"
        base_manager_name = "objects"
        verbose_name = _("user")
        verbose_name_plural = _("users")
        ordering = ["pk"]

    def __str__(self) -> str:
        default = super().__str__()
        if self.last_login:
            return f"{default} - {self.last_login.astimezone(DEFAULT_TIMEZONE).strftime('%d.%m.%Y %H:%M')}"
        return default

    def get_display_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    def get_preferred_language(self) -> Literal["fi", "sv", "en"]:
        return self.preferred_language or settings.LANGUAGE_CODE  # type: ignore[return-value]

    @property
    def active_general_roles(self) -> list[UserRoleChoice]:
        """Get the user's general roles."""
        if hasattr(self, "_general_roles"):
            return self._general_roles

        # Use prefetched roles if available (see `UserQuerySet.with_active_roles`)
        prefetched: list[GeneralRole] | None = getattr(self, "prefetched_active_general_roles", None)
        if prefetched is not None:
            self._general_roles = [UserRoleChoice(general_role.role) for general_role in prefetched]
            return self._general_roles

        qs = self.general_roles.filter(is_role_active=True).values_list("role", flat=True)
        self._general_roles = [UserRoleChoice(role) for role in qs]
        return self._general_roles

    @property
    def active_general_permissions(self) -> list[UserPermissionChoice]:
        """Get the user's general permissions."""
        if hasattr(self, "_general_permissions"):
            return self._general_permissions
        roles = self.active_general_roles
        self._general_permissions = sorted({permission for role in roles for permission in role.permissions})
        return self._general_permissions

    @property
    def active_unit_roles(self) -> dict[int, list[UserRoleChoice]]:
        """
        Get unit roles by unit id for the user.

        Output format:
        {
            1: [UserRoleChoice.RESERVER, UserRoleChoice.VIEWER],
            2: [UserRoleChoice.HANDLER],
        }
        """
        if hasattr(self, "_unit_roles"):
            return self._unit_roles
        self._calculate_active_unit_roles()
        return self._unit_roles

    @property
    def active_unit_permissions(self) -> dict[int, list[UserPermissionChoice]]:
        """Get permissions by unit id for the user."""
        if hasattr(self, "_unit_permissions"):
            return self._unit_permissions

        self._unit_permissions = {
            unit_id: sorted({permission for role in roles for permission in role.permissions})
            for unit_id, roles in self.active_unit_roles.items()
        }
        return self._unit_permissions

    @property
    def active_unit_group_roles(self) -> dict[int, list[UserRoleChoice]]:
        """
        Get unit roles by unit group id for the user.

        Output format:
        {
            1: [UserRoleChoice.RESERVER, UserRoleChoice.VIEWER],
            2: [UserRoleChoice.HANDLER],
        }
        """
        if hasattr(self, "_unit_group_roles"):
            return self._unit_group_roles
        self._calculate_active_unit_roles()
        return self._unit_group_roles

    @property
    def active_unit_group_permissions(self) -> dict[int, list[UserPermissionChoice]]:
        """Get permissions by unit group id for the user."""
        if hasattr(self, "_unit_group_permissions"):
            return self._unit_group_permissions

        self._unit_group_permissions = {
            unit_group_id: sorted({permission for role in roles for permission in role.permissions})
            for unit_group_id, roles in self.active_unit_group_roles.items()
        }
        return self._unit_group_permissions

    def _calculate_active_unit_roles(self) -> None:
        """Calculate all unit roles by unit id and unit group id for the user."""
        # Do not set these to `self` yet, due to possible race conditions when multiple requests are made simultaneously
        unit_roles: dict[int, list[UserRoleChoice]] = {}
        unit_group_roles: dict[int, list[UserRoleChoice]] = {}

        # Use prefetched roles if available (see `UserQuerySet.with_active_roles`)
        active_unit_roles: Iterable[UnitRole] | None = getattr(self, "prefetched_active_unit_roles", None)
        if active_unit_roles is None:
            active_unit_roles = self.unit_roles.filter(is_role_active=True).prefetch_related("units", "unit_groups")

        unit_role: UnitRole
        for unit_role in active_unit_roles:
            for unit in unit_role.units.all():
                if unit_role.is_from_ad_group and not unit.allow_permissions_from_ad_groups:
                    continue
                unit_roles.setdefault(int(unit.pk), []).append(UserRoleChoice(unit_role.role))
            for unit_group in unit_role.unit_groups.all():
                unit_group_roles.setdefault(int(unit_group.pk), []).append(UserRoleChoice(unit_role.role))

        # Remove duplicates and sort roles alphabetically
        self._unit_roles = {pk: sorted(set(roles)) for pk, roles in unit_roles.items()}
        self._unit_group_roles = {pk: sorted(set(roles)) for pk, roles in unit_group_roles.items()}

    @cached_property
    def current_social_auth(self) -> UserSocialAuth | None:
        # After login in once, the user will have a UserSocialAuth entry created for it.
        # This entry is updated when the user logs in again, so we can use it to get the
        # latest login information. If the user has multiple entries (for some reason),
        # we use the latest modified one.
        return self.social_auth.order_by("-modified").first()

    @lookup_property
    def current_id_token() -> str | None:
        """The raw ID token from the user's latest social auth entry, if any."""
        from social_django.models import UserSocialAuth

        sq = models.Subquery(
            queryset=(
                UserSocialAuth.objects
                .filter(user=models.OuterRef("pk"))
                .order_by("-modified")
                .annotate(id_token=KeyTextTransform("id_token", "extra_data"))
                .values("id_token")[:1]
            ),
            output_field=models.TextField(null=True),
        )
        return sq  # type: ignore[return-value]  # noqa: RET504

    @current_id_token.override
    def _(self) -> str | None:
        social_auth = self.current_social_auth
        if social_auth is None:
            return None
        return social_auth.extra_data.get("id_token")

    @property
    def id_token(self) -> IDToken | None:
        raw_id_token: str | None = self.current_id_token
        if raw_id_token is None:
            return None

        payload = get_jwt_payload(raw_id_token)
        return IDToken(
            iss=payload.get("iss"),
            sub=payload.get("sub"),
            aud=payload.get("aud"),
            jti=payload.get("jti"),
            typ=payload.get("typ"),
            exp=payload.get("exp"),
            iat=payload.get("iat"),
            auth_time=payload.get("auth_time"),
            nonce=payload.get("nonce"),
            at_hash=payload.get("at_hash"),
            name=payload.get("name"),
            preferred_username=payload.get("preferred_username"),
            given_name=payload.get("given_name"),
            family_name=payload.get("family_name"),
            email=payload.get("email"),
            email_verified=payload.get("email_verified"),
            ad_groups=payload.get("ad_groups"),
            azp=payload.get("azp"),
            sid=payload.get("sid"),
            session_state=payload.get("session_state"),
            amr=payload.get("amr"),
            loa=payload.get("loa"),
        )

    @property
    def access_token(self) -> str | None:
        """KeyCloak access token"""
        social_auth = self.current_social_auth
        if social_auth is None:
            return None
        extra_data: ExtraData = social_auth.extra_data
        return extra_data["access_token"]

    @property
    def refresh_token(self) -> str | None:
        """KeyCloak refresh token"""
        social_auth = self.current_social_auth
        if social_auth is None:
            return None
        extra_data: ExtraData = social_auth.extra_data
        return extra_data["refresh_token"]


# Set the permissions descriptor to the AnonymousUser class
AnonymousUser.permissions = PermissionResolver()  # type: ignore[attr-defined]


class ProfileUser(SerializableModelMixin, User):
    """User model for the GDPR API"""

    objects: ClassVar[ProfileUserManager] = LazyModelManager.new()

    class Meta:
        proxy = True

    # For GDPR API
    serialize_fields = (
        {"name": "user", "accessor": lambda user: user.get_full_name()},
        {"name": "email"},
        {"name": "date_of_birth"},
        {"name": "reservations"},
        {"name": "applications"},
    )

    @property
    def user(self) -> User:
        """Needed for GDPR API"""
        return self


class ProxyUserSocialAuth(UserSocialAuth):
    """
    Sets the session expiry on social login.
    'social_django' calls 'session.set_expiry()' after 'login()', so it overwrites
    the session expiry that the 'user_logged_in' signal sets.
    `ProxyDjangoStorage` points to this.
    """

    class Meta:
        proxy = True

    def expiration_datetime(self) -> datetime.timedelta:
        # 'social_django' calls this when 'SESSION_EXPIRATION' is enabled.
        # The base class aliases this to 'expiration_timedelta', which also decides
        # when the provider's access token is expired, so that method is not overridden.
        session_expiry = self.user.actions.get_session_expiry()
        return datetime_difference(start_datetime=local_datetime(), end_datetime=session_expiry)
