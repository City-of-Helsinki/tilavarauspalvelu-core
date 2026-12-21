import datetime
import uuid
from decimal import Decimal
from typing import Any

import pytest
from django.conf import settings

from tilavarauspalvelu.integrations.sentry import SentryLogger
from tilavarauspalvelu.integrations.verkkokauppa.payment.exceptions import ParsePaymentError
from tilavarauspalvelu.integrations.verkkokauppa.payment.types import (
    Payment,
    WebShopPaymentGateway,
    WebShopPaymentStatus,
)

from tests.helpers import as_mock, exact, patch_method

get_payment_response: dict[str, Any] = {
    "paymentId": "08c2d282-eb98-3271-a3fc-81fe200f129b_at_20211115-122645",
    "namespace": "tilavarauspalvelu",
    "orderId": "08c2d282-eb98-3271-a3fc-81fe200f129b",
    "userId": "Esperanza_Daniel23",
    "status": WebShopPaymentStatus.CREATED.value,
    "paymentMethod": "nordea",
    "paymentType": "order",
    "totalExclTax": 100,
    "total": 124,
    "taxAmount": 24,
    "description": "Test description",
    "additionalInfo": '{"payment_method": nordea}',
    "token": "354477a1a009a1514fa3cc1132179a60163f5650aaf27ec98bb98158b04e0a63",
    "timestamp": "20211115-122645",
    "paymentMethodLabel": "Nordea",
    "paymentGateway": WebShopPaymentGateway.PAYTRAIL.value,
}


def test_verkkokauppa__payment_types__payment__from_json() -> None:
    payment = Payment.from_json(get_payment_response)
    assert payment == Payment(
        payment_id="08c2d282-eb98-3271-a3fc-81fe200f129b_at_20211115-122645",
        namespace="tilavarauspalvelu",
        order_id=uuid.UUID("08c2d282-eb98-3271-a3fc-81fe200f129b"),
        user_id="Esperanza_Daniel23",
        status=WebShopPaymentStatus.CREATED.value,
        payment_method="nordea",
        payment_type="order",
        total_excl_tax=Decimal(100),
        total=Decimal(124),
        tax_amount=Decimal(24),
        description="Test description",
        additional_info='{"payment_method": nordea}',
        token="354477a1a009a1514fa3cc1132179a60163f5650aaf27ec98bb98158b04e0a63",
        timestamp=datetime.datetime(2021, 11, 15, 12, 26, 45, tzinfo=settings.VERKKOKAUPPA_TIMEZONE),
        payment_method_label="Nordea",
        payment_gateway=WebShopPaymentGateway.PAYTRAIL.value,
    )


@patch_method(SentryLogger.log_exception)
def test_verkkokauppa__payment_types__payment__from_json__raises_exception_if_key_is_missing() -> None:
    response = get_payment_response.copy()
    response.pop("paymentId")
    with pytest.raises(ParsePaymentError, match=exact("Could not parse payment: 'paymentId'")):
        Payment.from_json(response)

    assert as_mock(SentryLogger.log_exception).call_count == 1


@patch_method(SentryLogger.log_exception)
def test_verkkokauppa__payment_types__payment__from_json__raises_exception_if_value_is_invalid() -> None:
    response = get_payment_response.copy()
    response["orderId"] = "invalid-id"
    with pytest.raises(ParsePaymentError, match=exact("Could not parse payment: badly formed hexadecimal UUID string")):
        Payment.from_json(response)

    assert as_mock(SentryLogger.log_exception).call_count == 1
