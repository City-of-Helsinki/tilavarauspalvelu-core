import pytest

from tilavarauspalvelu.enums import AccessType, AccessTypeWithMultivalued, OrderStatus, OrderStatusWithFree, PriceUnit
from tilavarauspalvelu.exceptions import UnhandledChoiceError

from tests.helpers import exact


def test_order_status_and_order_status_with_free_match() -> None:
    order_statuses = sorted(OrderStatus)
    order_free_statuses = sorted(OrderStatusWithFree)

    assert "FREE" in order_free_statuses
    assert "FREE" not in order_statuses

    order_free_statuses.remove(OrderStatusWithFree.FREE)

    assert order_statuses == order_free_statuses


def test_access_type_and_access_type_with_multivalued_match() -> None:
    access_types = sorted(AccessType)
    access_types_with_multivalued = sorted(AccessTypeWithMultivalued)

    assert "MULTIVALUED" in access_types_with_multivalued
    assert "MULTIVALUED" not in access_types

    access_types_with_multivalued.remove(AccessTypeWithMultivalued.MULTIVALUED)

    assert access_types == access_types_with_multivalued


def test_price_unit__in_minutes__fixed() -> None:
    msg = "Price unit FIXED cannot be represented in minutes."
    with pytest.raises(UnhandledChoiceError, match=exact(msg)):
        _ = PriceUnit.FIXED.in_minutes
