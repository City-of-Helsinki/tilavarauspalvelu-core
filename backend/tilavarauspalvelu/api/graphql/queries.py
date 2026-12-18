"""
Import all ObjectTypes backing django models to this file.
This avoids issues in creating mutation classes (see mutation.py for more information).
Note that the type should be imported here even if it's not imported to `schema.py`,
simply so that it's registered before any mutations.
"""

from .extensions import converters  # noqa: F401  # isort:skip

from .types.age_group.types import AgeGroupAllNode, AgeGroupNode
from .types.allocated_time_slot.types import AllocatedTimeSlotNode
from .types.application.types import ApplicationNode
from .types.application_round.types import ApplicationRoundNode
from .types.application_round_time_slot.types import ApplicationRoundTimeSlotNode
from .types.application_section.types import ApplicationSectionNode
from .types.banner_notification.types import BannerNotificationNode
from .types.equipment.types import EquipmentAllNode, EquipmentNode
from .types.equipment_category.types import EquipmentCategoryNode
from .types.helsinki_profile.types import HelsinkiProfileDataNode
from .types.intended_use.types import IntendedUseAllNode, IntendedUseNode
from .types.participant_gender.types import ParticipantGenderAllNode, ParticipantGenderNode
from .types.payment_merchant.types import PaymentMerchantNode
from .types.payment_order.types import PaymentOrderNode
from .types.payment_product.types import PaymentProductNode
from .types.permissions.types import GeneralRoleNode, PermissionCheckerType, UnitRoleNode
from .types.price_component.types import PriceComponentNode
from .types.price_option.types import PriceOptionNode
from .types.pricing_group.types import PricingGroupNode
from .types.rejected_occurrence.types import RejectedOccurrenceNode
from .types.reservation.types import ReservationNode
from .types.reservation_cancel_reason.types import ReservationCancelReasonType
from .types.reservation_deny_reason.types import ReservationDenyReasonAllNode, ReservationDenyReasonNode
from .types.reservation_price_line.types import ReservationPriceLineNode, ReservationPriceType
from .types.reservation_purpose.types import ReservationPurposeAllNode, ReservationPurposeNode
from .types.reservation_series.types import ReservationSeriesNode
from .types.reservation_unit.types import ReservationUnitAllNode, ReservationUnitNode
from .types.reservation_unit_access_type.types import ReservationUnitAccessTypeNode
from .types.reservation_unit_cancellation_rule.types import (
    ReservationUnitCancellationRuleAllNode,
    ReservationUnitCancellationRuleNode,
)
from .types.reservation_unit_image.types import ReservationUnitImageNode
from .types.reservation_unit_option.types import ReservationUnitOptionNode
from .types.reservation_unit_pricing_group.types import ReservationUnitPricingGroupNode
from .types.reservation_unit_type.types import ReservationUnitTypeAllNode, ReservationUnitTypeNode
from .types.resource.types import ResourceNode
from .types.sales_item.types import SalesItemAllNode, SalesItemNode
from .types.space.types import SpaceNode
from .types.sport.types import SportAllNode, SportNode
from .types.suitable_time_range.types import SuitableTimeRangeNode
from .types.tax_level.types import TaxLevelAllNode, TaxLevelNode
from .types.terms_of_use.types import TermsOfUseAllNode, TermsOfUseNode
from .types.unit.types import UnitAllNode, UnitNode
from .types.unit_group.types import UnitGroupAllNode, UnitGroupNode
from .types.user.types import ApplicantNode, UserNode

__all__ = [
    "AgeGroupAllNode",
    "AgeGroupNode",
    "AllocatedTimeSlotNode",
    "ApplicantNode",
    "ApplicationNode",
    "ApplicationRoundNode",
    "ApplicationRoundTimeSlotNode",
    "ApplicationSectionNode",
    "BannerNotificationNode",
    "EquipmentAllNode",
    "EquipmentCategoryNode",
    "EquipmentNode",
    "GeneralRoleNode",
    "HelsinkiProfileDataNode",
    "IntendedUseAllNode",
    "IntendedUseNode",
    "ParticipantGenderAllNode",
    "ParticipantGenderNode",
    "PaymentMerchantNode",
    "PaymentOrderNode",
    "PaymentProductNode",
    "PermissionCheckerType",
    "PriceComponentNode",
    "PriceOptionNode",
    "PricingGroupNode",
    "RejectedOccurrenceNode",
    "ReservationCancelReasonType",
    "ReservationDenyReasonAllNode",
    "ReservationDenyReasonNode",
    "ReservationNode",
    "ReservationPriceLineNode",
    "ReservationPriceType",
    "ReservationPurposeAllNode",
    "ReservationPurposeNode",
    "ReservationSeriesNode",
    "ReservationUnitAccessTypeNode",
    "ReservationUnitAllNode",
    "ReservationUnitCancellationRuleAllNode",
    "ReservationUnitCancellationRuleNode",
    "ReservationUnitImageNode",
    "ReservationUnitNode",
    "ReservationUnitOptionNode",
    "ReservationUnitPricingGroupNode",
    "ReservationUnitTypeAllNode",
    "ReservationUnitTypeNode",
    "ResourceNode",
    "SalesItemAllNode",
    "SalesItemNode",
    "SpaceNode",
    "SportAllNode",
    "SportNode",
    "SuitableTimeRangeNode",
    "TaxLevelAllNode",
    "TaxLevelNode",
    "TermsOfUseAllNode",
    "TermsOfUseNode",
    "UnitAllNode",
    "UnitGroupAllNode",
    "UnitGroupNode",
    "UnitNode",
    "UnitRoleNode",
    "UserNode",
]
