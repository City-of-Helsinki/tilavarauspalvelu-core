import datetime
from typing import TYPE_CHECKING, Any

import graphene
from django.contrib.auth import logout
from graphene import Field
from graphene_django_extensions.errors import (
    GQLCodeError,
    GQLNodePermissionDeniedError,
    GQLNotFoundError,
    GQLValidationError,
)
from query_optimizer import DjangoListField, optimize_single
from query_optimizer.compiler import optimize
from rest_framework.exceptions import ValidationError

from tilavarauspalvelu.enums import ReservationCancelReasonChoice, UserPermissionChoice
from tilavarauspalvelu.exceptions import PriceCalculationError
from tilavarauspalvelu.integrations.helsinki_profile.clients import HelsinkiProfileClient
from tilavarauspalvelu.models import (
    AllocatedTimeSlot,
    ApplicationRound,
    PaymentOrder,
    PriceOption,
    PricingGroup,
    Reservation,
    ReservationUnit,
    User,
)
from tilavarauspalvelu.models.banner_notification.model import BannerNotification
from tilavarauspalvelu.services.pricing.application_round_options import application_round_price_options
from tilavarauspalvelu.services.pricing.changes import preview_price_component_changes
from tilavarauspalvelu.services.pricing.price_lines import build_price_lines
from tilavarauspalvelu.translation import translated
from tilavarauspalvelu.typing import error_codes
from utils.date_utils import datetime_difference

from .mutations import (
    AllocatedTimeSlotCreateMutation,
    AllocatedTimeSlotDeleteMutation,
    ApplicationCancelMutation,
    ApplicationCreateMutation,
    ApplicationSectionCreateMutation,
    ApplicationSectionDeleteMutation,
    ApplicationSectionReservationCancellationMutation,
    ApplicationSectionUpdateMutation,
    ApplicationSendMutation,
    ApplicationUpdateMutation,
    ApplicationWorkingMemoMutation,
    BannerNotificationCreateMutation,
    BannerNotificationDeleteMutation,
    BannerNotificationUpdateMutation,
    CurrentUserUpdateMutation,
    EquipmentCategoryCreateMutation,
    EquipmentCategoryDeleteMutation,
    EquipmentCategoryUpdateMutation,
    EquipmentCreateMutation,
    EquipmentDeleteMutation,
    EquipmentUpdateMutation,
    IntendedUseCreateMutation,
    IntendedUseUpdateMutation,
    PriceOptionCreateMutation,
    PriceOptionUpdateMutation,
    PricingGroupComponentsUpdateMutation,
    PricingGroupCreateMutation,
    PricingGroupUpdateMutation,
    RejectAllApplicationOptionsMutation,
    RejectAllSectionOptionsMutation,
    ReservationAdjustTimeMutation,
    ReservationApproveMutation,
    ReservationCancellationMutation,
    ReservationConfirmMutation,
    ReservationCreateMutation,
    ReservationDeleteTentativeMutation,
    ReservationDenyMutation,
    ReservationRefundMutation,
    ReservationRequiresHandlingMutation,
    ReservationSeriesAddMutation,
    ReservationSeriesChangeAccessCodeMutation,
    ReservationSeriesCreateMutation,
    ReservationSeriesDenyMutation,
    ReservationSeriesRepairAccessCodeMutation,
    ReservationSeriesRescheduleMutation,
    ReservationSeriesUpdateMutation,
    ReservationStaffAdjustTimeMutation,
    ReservationStaffChangeAccessCodeMutation,
    ReservationStaffCreateMutation,
    ReservationStaffModifyMutation,
    ReservationStaffRepairAccessCodeMutation,
    ReservationUnitArchiveMutation,
    ReservationUnitCreateMutation,
    ReservationUnitImageCreateMutation,
    ReservationUnitImageDeleteMutation,
    ReservationUnitImageUpdateMutation,
    ReservationUnitOptionUpdateMutation,
    ReservationUnitPricingScheduleUpdateMutation,
    ReservationUnitUpdateMutation,
    ReservationUpdateMutation,
    ReservationWorkingMemoMutation,
    ResourceCreateMutation,
    ResourceDeleteMutation,
    ResourceUpdateMutation,
    RestoreAllApplicationOptionsMutation,
    RestoreAllSectionOptionsMutation,
    SetApplicationRoundHandledMutation,
    SetApplicationRoundResultsSentMutation,
    SpaceCreateMutation,
    SpaceDeleteMutation,
    SpaceUpdateMutation,
    UnitUpdateMutation,
    UserStaffUpdateMutation,
)
from .queries import (
    AgeGroupNode,
    AllocatedTimeSlotNode,
    ApplicationNode,
    ApplicationRoundNode,
    ApplicationSectionNode,
    BannerNotificationNode,
    EquipmentAllNode,
    EquipmentCategoryNode,
    EquipmentNode,
    HelsinkiProfileDataNode,
    IntendedUseNode,
    ParticipantGenderNode,
    PaymentOrderNode,
    PermissionCheckerType,
    PriceOptionNode,
    PricingGroupNode,
    PricingGroupPricePreviewType,
    RejectedOccurrenceNode,
    ReservationCancelReasonType,
    ReservationDenyReasonNode,
    ReservationNode,
    ReservationPriceType,
    ReservationPurposeNode,
    ReservationSeriesNode,
    ReservationUnitAllNode,
    ReservationUnitCancellationRuleNode,
    ReservationUnitNode,
    ReservationUnitTypeNode,
    ResourceNode,
    SalesItemNode,
    SpaceNode,
    SportNode,
    TaxLevelNode,
    TermsOfUseNode,
    UnitAllNode,
    UnitGroupNode,
    UnitNode,
    UserNode,
)
from .types.payment_order.permissions import PaymentOrderPermission
from .types.price_component.serializers import build_price_component_inputs
from .types.reservation_cancel_reason.types import CancelReasonDict

if TYPE_CHECKING:
    from django.db import models

    from tilavarauspalvelu.api.graphql.types.pricing_group.serializers import PricingGroupComponentsSerializer
    from tilavarauspalvelu.integrations.helsinki_profile.typing import UserProfileInfo
    from tilavarauspalvelu.services.pricing.changes import PricePreview
    from tilavarauspalvelu.services.pricing.price_lines import PriceLines
    from tilavarauspalvelu.typing import AnyUser, GQLInfo


class Query(graphene.ObjectType):
    #
    # Seasonal booking
    application_round = ApplicationRoundNode.Node()
    application_rounds = ApplicationRoundNode.Connection()
    application_round_price_options = Field(
        graphene.List(graphene.NonNull(PriceOptionNode)),
        required=True,
        application_round=graphene.Int(required=True),
        description="Price options that the applicant can select for the application sections of the round.",
    )
    application = ApplicationNode.Node()
    applications = ApplicationNode.Connection()
    application_section = ApplicationSectionNode.Node()
    application_sections = ApplicationSectionNode.Connection()
    sports = SportNode.ListField()
    participant_genders = ParticipantGenderNode.ListField()
    allocated_time_slots = AllocatedTimeSlotNode.Connection()
    affecting_allocated_time_slots = DjangoListField(
        AllocatedTimeSlotNode,
        reservation_unit=graphene.NonNull(graphene.Int),
        begin_date=graphene.NonNull(graphene.Date),
        end_date=graphene.NonNull(graphene.Date),
        description=(
            "Return all allocations that affect allocations for given reservation unit "
            "(through space hierarchy or common resource) during the given time period."
        ),
        no_filters=True,
    )
    #
    # Reservable entities
    unit = UnitNode.Node()
    units = UnitNode.Connection()
    units_all = UnitAllNode.ListField()
    resource = ResourceNode.Node()
    resources = ResourceNode.Connection()
    space = SpaceNode.Node()
    spaces = SpaceNode.Connection()
    equipment = EquipmentNode.Node()
    equipments = EquipmentNode.Connection()
    equipments_all = EquipmentAllNode.ListField()
    equipment_category = EquipmentCategoryNode.Node()
    equipment_categories = EquipmentCategoryNode.Connection()
    #
    # Reservation units
    reservation_unit = ReservationUnitNode.Node()
    reservation_units = ReservationUnitNode.Connection()
    reservation_units_all = ReservationUnitAllNode.ListField()
    reservation_unit_types = ReservationUnitTypeNode.Connection()
    reservation_unit_cancellation_rules = ReservationUnitCancellationRuleNode.Connection()
    tax_levels = TaxLevelNode.Connection()
    sales_items = SalesItemNode.Connection()
    pricing_group = PricingGroupNode.Node()
    pricing_groups = PricingGroupNode.Connection()
    pricing_group_price_preview = Field(
        PricingGroupPricePreviewType,
        # The same input as the batch mutation of the components, so that a preview can use the unsaved batch.
        changes=graphene.Argument(
            PricingGroupComponentsUpdateMutation._meta.arguments["input"].get_type(), required=True
        ),
        price_option=graphene.Int(),
        begins_at=graphene.DateTime(required=True),
        ends_at=graphene.DateTime(required=True),
        description=(
            "Calculate the price lines that a reservation with the given input would get from the pricing group "
            "with a batch of unsaved changes. Also give the coverage errors of the changed pricing group."
        ),
    )
    price_option = PriceOptionNode.Node()
    intended_uses = IntendedUseNode.Connection()
    #
    # Reservations
    reservation = ReservationNode.Node()
    reservations = ReservationNode.Connection()
    affecting_reservations = DjangoListField(
        ReservationNode,
        description=(
            "Find all reservations that affect other reservations through the space hierarchy or a common resource."
        ),
        for_units=graphene.List(
            graphene.Int,
            default_value=(),
            description="Reservations should contain at least one reservation unit that belongs to any of these units.",
        ),
        for_reservation_units=graphene.List(
            graphene.Int,
            default_value=(),
            description="Reservations should contain at least one these reservation units.",
        ),
    )
    reservation_price = Field(
        ReservationPriceType,
        reservation_unit=graphene.Int(required=True),
        price_option=graphene.Int(),
        begins_at=graphene.DateTime(required=True),
        ends_at=graphene.DateTime(required=True),
        description="Calculate the price lines that a reservation with the given input would get.",
    )
    reservation_series = ReservationSeriesNode.Node()
    paged_reservation_series = ReservationSeriesNode.Connection()
    rejected_occurrence = RejectedOccurrenceNode.Node()
    rejected_occurrences = RejectedOccurrenceNode.Connection()
    reservation_cancel_reasons = Field(graphene.List(graphene.NonNull(ReservationCancelReasonType)), required=True)
    reservation_deny_reasons = ReservationDenyReasonNode.Connection()
    reservation_purposes = ReservationPurposeNode.Connection()
    age_groups = AgeGroupNode.Connection()
    order = Field(PaymentOrderNode, order_uuid=graphene.String(required=True))
    #
    # User
    current_user = UserNode.Field()
    check_permissions = Field(
        PermissionCheckerType,
        permission=graphene.NonNull(graphene.Enum.from_enum(UserPermissionChoice)),
        units=graphene.List(graphene.NonNull(graphene.Int)),
        require_all=graphene.Argument(graphene.Boolean, default_value=False),
    )
    profile_data = Field(
        HelsinkiProfileDataNode,
        application_pk=graphene.Int(description="View profile data for this application's user."),
        reservation_pk=graphene.Int(description="View profile data for this reservation's user."),
        description=(
            "Get information about a user from Helsinki profile. "
            "If user is not a profile user, still return data stored in our database, e.g. first and last name. "
            "Use only one of 'reservation_pk' or 'application_pk' to select the user. "
            "This determines the required permissions to view the user's data."
        ),
    )
    #
    # Misc.
    terms_of_use = TermsOfUseNode.Connection()
    banner_notification = BannerNotificationNode.Node()
    banner_notifications = BannerNotificationNode.Connection()
    unit_groups = UnitGroupNode.Connection()

    def resolve_current_user(root: object, info: GQLInfo, **kwargs: Any) -> User | None:
        if not info.context.user.is_active:
            logout(info.context)
            return None

        if info.context.user.is_anonymous:
            return None

        HelsinkiProfileClient.ensure_token_valid(user=info.context.user, session=info.context.session)
        return optimize_single(User.objects.all(), info, max_complexity=15, pk=info.context.user.pk)

    def resolve_profile_data(root: object, info: GQLInfo, **kwargs: Any) -> UserProfileInfo:
        reservation_pk: int | None = kwargs.get("reservation_pk")
        application_pk: int | None = kwargs.get("application_pk")
        return HelsinkiProfileDataNode.get_data(info, application_pk=application_pk, reservation_pk=reservation_pk)

    def resolve_order(root: object, info: GQLInfo, *, order_uuid: str, **kwargs: Any) -> PaymentOrder | None:
        queryset = optimize(PaymentOrder.objects.filter(remote_id=order_uuid, reservation__isnull=False), info)
        order = next(iter(queryset), None)  # Avoids adding additional ordering.
        if order is None:
            msg = f"PaymentOrder-object with orderUuid='{order_uuid}' does not exist."
            raise GQLNotFoundError(msg)

        if PaymentOrderPermission.has_node_permission(order, info.context.user, {}):
            return order
        return None

    def resolve_application_round_price_options(
        root: object,
        info: GQLInfo,
        *,
        application_round: int,
    ) -> list[PriceOption]:
        application_round_instance = ApplicationRound.objects.filter(pk=application_round).first()
        if application_round_instance is None:
            msg = f"Application round with pk {application_round} does not exist."
            raise GQLNotFoundError(msg)

        return application_round_price_options(application_round_instance)

    def resolve_reservation_price(
        root: object,
        info: GQLInfo,
        *,
        reservation_unit: int,
        begins_at: datetime.datetime,
        ends_at: datetime.datetime,
        price_option: int | None = None,
    ) -> PriceLines:
        # The price calculation loops once for each day, and this query is public.
        interval = datetime_difference(start_datetime=begins_at, end_datetime=ends_at)
        if interval > datetime.timedelta(days=366):
            msg = "Reservation price can be calculated for at most 366 days."
            raise GQLCodeError(msg, code=error_codes.RESERVATION_PRICE_INTERVAL_TOO_LONG)

        reservation_unit_instance = ReservationUnit.objects.filter(pk=reservation_unit).first()
        if reservation_unit_instance is None:
            msg = f"Reservation unit with pk {reservation_unit} does not exist."
            raise GQLNotFoundError(msg)

        price_option_instance: PriceOption | None = None
        if price_option is not None:
            price_option_instance = PriceOption.objects.filter(pk=price_option).first()
            if price_option_instance is None:
                msg = f"Price option with pk {price_option} does not exist."
                raise GQLNotFoundError(msg)

            if not price_option_instance.is_active:
                msg = "Price option is not active."
                raise GQLCodeError(msg, code=error_codes.PRICE_OPTION_INACTIVE)

        try:
            return build_price_lines(
                reservation_unit=reservation_unit_instance,
                price_option=price_option_instance,
                begin=begins_at,
                end=ends_at,
            )
        except PriceCalculationError as error:
            raise GQLCodeError(str(error), code=error_codes.PRICE_CALCULATION_FAILED) from error

    def resolve_pricing_group_price_preview(
        root: object,
        info: GQLInfo,
        *,
        changes: dict[str, Any],
        begins_at: datetime.datetime,
        ends_at: datetime.datetime,
        price_option: int | None = None,
    ) -> PricePreview:
        # The price calculation loops once for each day.
        interval = datetime_difference(start_datetime=begins_at, end_datetime=ends_at)
        if interval > datetime.timedelta(days=366):
            msg = "Reservation price can be calculated for at most 366 days."
            raise GQLCodeError(msg, code=error_codes.RESERVATION_PRICE_INTERVAL_TOO_LONG)

        pricing_group = PricingGroup.objects.filter(pk=changes["pk"]).first()
        if pricing_group is None:
            msg = f"Pricing group with pk {changes['pk']} does not exist."
            raise GQLNotFoundError(msg)

        if not info.context.user.permissions.can_manage_pricing_group(pricing_group):
            msg = "No permission to view the price preview of this pricing group."
            raise GQLNodePermissionDeniedError(msg)

        price_option_instance: PriceOption | None = None
        if price_option is not None:
            price_option_instance = PriceOption.objects.filter(pk=price_option).first()
            if price_option_instance is None:
                msg = f"Price option with pk {price_option} does not exist."
                raise GQLNotFoundError(msg)

        # The batch mutation validates with a copy of its serializer that accepts the pk of a nested component.
        serializer_class: type[PricingGroupComponentsSerializer] = (
            PricingGroupComponentsUpdateMutation._meta.serializer_class  # type: ignore[assignment]
        )
        serializer = serializer_class(
            instance=pricing_group,
            data=changes,
            context={"request": info.context},
            partial=True,
        )
        try:
            serializer.is_valid(raise_exception=True)
            return preview_price_component_changes(
                pricing_group=pricing_group,
                component_inputs=build_price_component_inputs(serializer.validated_data.get("components", [])),
                deleted_component_pks=serializer.validated_data.get("deleted_components", []),
                price_option=price_option_instance,
                begin=begins_at,
                end=ends_at,
            )
        except ValidationError as error:
            raise GQLValidationError(error) from error

    def resolve_check_permissions(root: object, info: GQLInfo, **kwargs: Any) -> dict[str, bool]:
        return PermissionCheckerType.run(
            user=info.context.user,
            permission=UserPermissionChoice(kwargs["permission"]),
            unit_ids=kwargs.get("units", []),
            require_all=kwargs.get("require_all", False),
        )

    def resolve_banner_notifications(root: object, info: GQLInfo, **kwargs: Any) -> models.QuerySet[BannerNotification]:
        user: AnyUser = info.context.user
        if user.permissions.can_manage_notifications():
            return BannerNotification.objects.all()
        if kwargs.get("is_visible"):
            return BannerNotification.objects.all().visible(info.context.user)
        return BannerNotification.objects.none()

    def resolve_affecting_allocated_time_slots(
        root: object,
        info: GQLInfo,
        reservation_unit: int,
        begin_date: datetime.date,
        end_date: datetime.date,
    ) -> models.QuerySet:
        return AllocatedTimeSlot.objects.all().affecting_allocations(reservation_unit, begin_date, end_date)

    def resolve_affecting_reservations(
        root: object,
        info: GQLInfo,
        for_units: list[int],
        for_reservation_units: list[int],
        **kwargs: Any,
    ) -> models.QuerySet:
        return Reservation.objects.all().affecting_reservations(for_units, for_reservation_units)

    def resolve_reservation_cancel_reasons(root: object, info: GQLInfo, **kwargs: Any) -> list[CancelReasonDict]:
        return [
            CancelReasonDict(
                value=reason.value,
                reason_fi=translated(reason.label, "fi"),
                reason_en=translated(reason.label, "en"),
                reason_sv=translated(reason.label, "sv"),
            )
            for reason in ReservationCancelReasonChoice.user_selectable
        ]


class Mutation(graphene.ObjectType):
    #
    # Seasonal booking
    create_application = ApplicationCreateMutation.Field()
    update_application = ApplicationUpdateMutation.Field()
    send_application = ApplicationSendMutation.Field()
    cancel_application = ApplicationCancelMutation.Field()
    update_application_working_memo = ApplicationWorkingMemoMutation.Field()
    create_application_section = ApplicationSectionCreateMutation.Field()
    update_application_section = ApplicationSectionUpdateMutation.Field()
    delete_application_section = ApplicationSectionDeleteMutation.Field()
    create_allocated_timeslot = AllocatedTimeSlotCreateMutation.Field()
    delete_allocated_timeslot = AllocatedTimeSlotDeleteMutation.Field()
    update_reservation_unit_option = ReservationUnitOptionUpdateMutation.Field()
    reject_all_section_options = RejectAllSectionOptionsMutation.Field()
    restore_all_section_options = RestoreAllSectionOptionsMutation.Field()
    reject_all_application_options = RejectAllApplicationOptionsMutation.Field()
    restore_all_application_options = RestoreAllApplicationOptionsMutation.Field()
    cancel_all_application_section_reservations = ApplicationSectionReservationCancellationMutation.Field()
    set_application_round_handled = SetApplicationRoundHandledMutation.Field()
    set_application_round_results_sent = SetApplicationRoundResultsSentMutation.Field()
    #
    # Reservable entities
    update_unit = UnitUpdateMutation.Field()
    create_resource = ResourceCreateMutation.Field()
    update_resource = ResourceUpdateMutation.Field()
    delete_resource = ResourceDeleteMutation.Field()
    create_space = SpaceCreateMutation.Field()
    update_space = SpaceUpdateMutation.Field()
    delete_space = SpaceDeleteMutation.Field()
    create_equipment = EquipmentCreateMutation.Field()
    update_equipment = EquipmentUpdateMutation.Field()
    delete_equipment = EquipmentDeleteMutation.Field()
    create_equipment_category = EquipmentCategoryCreateMutation.Field()
    update_equipment_category = EquipmentCategoryUpdateMutation.Field()
    delete_equipment_category = EquipmentCategoryDeleteMutation.Field()
    #
    # Reservation unit
    create_reservation_unit = ReservationUnitCreateMutation.Field()
    update_reservation_unit = ReservationUnitUpdateMutation.Field()
    archive_reservation_unit = ReservationUnitArchiveMutation.Field()
    update_reservation_unit_pricing_schedule = ReservationUnitPricingScheduleUpdateMutation.Field()
    create_reservation_unit_image = ReservationUnitImageCreateMutation.Field()
    update_reservation_unit_image = ReservationUnitImageUpdateMutation.Field()
    delete_reservation_unit_image = ReservationUnitImageDeleteMutation.Field()
    create_pricing_group = PricingGroupCreateMutation.Field()
    update_pricing_group = PricingGroupUpdateMutation.Field()
    update_pricing_group_components = PricingGroupComponentsUpdateMutation.Field()
    create_price_option = PriceOptionCreateMutation.Field()
    update_price_option = PriceOptionUpdateMutation.Field()
    create_intended_use = IntendedUseCreateMutation.Field()
    update_intended_use = IntendedUseUpdateMutation.Field()
    #
    # Reservations
    create_reservation = ReservationCreateMutation.Field()
    create_staff_reservation = ReservationStaffCreateMutation.Field()
    update_reservation = ReservationUpdateMutation.Field()
    confirm_reservation = ReservationConfirmMutation.Field()
    cancel_reservation = ReservationCancellationMutation.Field()
    deny_reservation = ReservationDenyMutation.Field()
    delete_tentative_reservation = ReservationDeleteTentativeMutation.Field()
    approve_reservation = ReservationApproveMutation.Field()
    refund_reservation = ReservationRefundMutation.Field()
    require_handling_for_reservation = ReservationRequiresHandlingMutation.Field()
    update_reservation_working_memo = ReservationWorkingMemoMutation.Field()
    adjust_reservation_time = ReservationAdjustTimeMutation.Field()
    #
    # Staff reservations
    staff_adjust_reservation_time = ReservationStaffAdjustTimeMutation.Field()
    staff_reservation_modify = ReservationStaffModifyMutation.Field()
    staff_change_reservation_access_code = ReservationStaffChangeAccessCodeMutation.Field()
    staff_repair_reservation_access_code = ReservationStaffRepairAccessCodeMutation.Field()
    #
    # Reservation series
    create_reservation_series = ReservationSeriesCreateMutation.Field()
    update_reservation_series = ReservationSeriesUpdateMutation.Field()
    add_reservation_to_series = ReservationSeriesAddMutation.Field()
    reschedule_reservation_series = ReservationSeriesRescheduleMutation.Field()
    deny_reservation_series = ReservationSeriesDenyMutation.Field()
    change_reservation_series_access_code = ReservationSeriesChangeAccessCodeMutation.Field()
    repair_reservation_series_access_code = ReservationSeriesRepairAccessCodeMutation.Field()
    #
    # User
    update_current_user = CurrentUserUpdateMutation.Field()
    update_staff_user = UserStaffUpdateMutation.Field()
    #
    # Misc.
    create_banner_notification = BannerNotificationCreateMutation.Field()
    update_banner_notification = BannerNotificationUpdateMutation.Field()
    delete_banner_notification = BannerNotificationDeleteMutation.Field()


schema = graphene.Schema(query=Query, mutation=Mutation)
