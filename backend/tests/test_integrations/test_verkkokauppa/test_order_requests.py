import datetime
import uuid
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from urllib.parse import urljoin

import pytest
from requests import Timeout

from tilavarauspalvelu.integrations.sentry import SentryLogger
from tilavarauspalvelu.integrations.verkkokauppa.exceptions import VerkkokauppaConfigurationError
from tilavarauspalvelu.integrations.verkkokauppa.order.exceptions import (
    CancelOrderError,
    CreateOrderError,
    GetOrderError,
)
from tilavarauspalvelu.integrations.verkkokauppa.order.types import (
    CreateOrderParams,
    CreateSubscriptionOrderParams,
    Order,
    OrderCustomer,
    OrderItemMetaParams,
    OrderItemParams,
)
from tilavarauspalvelu.integrations.verkkokauppa.verkkokauppa_api_client import VerkkokauppaAPIClient
from utils.date_utils import local_datetime

from tests.helpers import (
    ResponseMock,
    as_mock,
    create_order_validation_error_response,
    create_subscription_order_response,
    exact,
    patch_method,
)

if TYPE_CHECKING:
    from pytest_django import Settings

create_order_params: CreateOrderParams = CreateOrderParams(
    namespace="test-namespace",
    user=uuid.UUID("657d6cfc-f048-11ec-b6f9-0ed952b261b2"),
    language="fi",
    price_net=Decimal("100.0"),
    price_vat=Decimal("24.0"),
    price_total=Decimal("124.0"),
    last_valid_purchase_datetime=datetime.datetime(2022, 11, 24, 12, 0, 0, tzinfo=datetime.UTC),
    items=[
        OrderItemParams(
            product_id=uuid.UUID("306ab20a-6b30-3ce3-95e8-fef818e6c30e"),
            product_name="Test Product Name",
            quantity=1,
            unit="pcs",
            row_price_net=Decimal(100),
            row_price_vat=Decimal(24),
            row_price_total=Decimal(124),
            price_net=Decimal(100),
            price_gross=Decimal(124),
            price_vat=Decimal(24),
            vat_percentage=Decimal(24),
            invoicing_date=None,
            meta=[
                OrderItemMetaParams(
                    key="firstKey",
                    value="First Test Value",
                    label="First Test Label",
                    visible_in_checkout=False,
                    ordinal="1",
                ),
                OrderItemMetaParams(
                    key="secondKey",
                    value="Second Test Value",
                    label="Second Test Label",
                    visible_in_checkout=True,
                    ordinal="2",
                ),
            ],
        )
    ],
    customer=OrderCustomer(
        first_name="John",
        last_name="Doe",
        email="john.doe@example.com",
        phone="+358123456789",
    ),
)

create_order_response = {
    "orderId": "79ccf2c7-afcf-3e49-80bd-38867c586f8f",
    "createdAt": "2021-11-12T12:40:41.873597",
    "namespace": "test-namespace",
    "user": "test-user",
    "items": [
        {
            "orderItemId": "10e64522-bc1b-4758-b8c0-14d42e0719d4",
            "orderId": "79ccf2c7-afcf-3e49-80bd-38867c586f8f",
            "productId": "306ab20a-6b30-3ce3-95e8-fef818e6c30e",
            "productName": "Test Product Name",
            "unit": "pcs",
            "quantity": 1,
            "rowPriceNet": "100",
            "rowPriceVat": "24",
            "rowPriceTotal": "124",
            "vatPercentage": "24",
            "priceNet": "100",
            "priceVat": "24",
            "priceGross": "124",
            "periodFrequency": None,
            "periodUnit": None,
            "periodCount": None,
            "startDate": None,
            "billingStartDate": None,
            "meta": [
                {
                    "orderItemMetaId": "60f1949a-e2c8-497c-b9d4-c1ae61d20973",
                    "orderItemId": "10e64522-bc1b-4758-b8c0-14d42e0719d4",
                    "orderId": "79ccf2c7-afcf-3e49-80bd-38867c586f8f",
                    "key": "testKey",
                    "value": "Test Value",
                    "label": "Test Label",
                    "visibleInCheckout": "false",
                    "ordinal": "1",
                }
            ],
        }
    ],
    "customer": {
        "firstName": "John",
        "lastName": "Doe",
        "email": "john.doe@example.com",
        "phone": "+358123456789",
    },
    "status": "draft",
    "type": "order",
    "subscriptionId": None,
    "checkoutUrl": "http://localhost:1234/79ccf2c7-afcf-3e49-80bd-38867c586f8f",
    "receiptUrl": "http://localhost:12344/c1c55d55-4ef6-4a4c-8195-4f5022ad8ed8",
    "loggedInCheckoutUrl": "http://localhost:1234/79ccf2c7-afcf-3e49-80bd-38867c586f8f",
    "priceNet": "100",
    "priceVat": "24",
    "priceTotal": "124",
}


create_subscription_order_params = CreateSubscriptionOrderParams(
    namespace="tilanvaraus",
    user=uuid.UUID("736a63a0-9644-4d47-8ae3-cdf0535e45ec"),
    language="fi",
    customer=OrderCustomer(
        first_name="Testi",
        last_name="Testaaja",
        email="testi.testaaja@example.com",
        phone="",
    ),
    invoicing_date=datetime.date(2027, 5, 31),
    last_valid_purchase_datetime=local_datetime(2027, 3, 15, 23, 59),
)

get_order_response: dict[str, Any] = {
    "orderId": "79ccf2c7-afcf-3e49-80bd-38867c586f8f",
    "namespace": "test-namespace",
    "user": "test-user",
    "createdAt": "2021-11-12T12:40:41.873597",
    "items": [
        {
            "orderItemId": "10e64522-bc1b-4758-b8c0-14d42e0719d4",
            "orderId": "79ccf2c7-afcf-3e49-80bd-38867c586f8f",
            "productId": "306ab20a-6b30-3ce3-95e8-fef818e6c30e",
            "productName": "Test Product Name",
            "unit": "pcs",
            "quantity": 2,
            "rowPriceNet": "100",
            "rowPriceVat": "24",
            "rowPriceTotal": "124",
            "vatPercentage": "24",
            "priceNet": "100",
            "priceVat": "24",
            "priceGross": "124",
            "periodFrequency": None,
            "periodUnit": None,
            "periodCount": None,
            "startDate": None,
            "billingStartDate": None,
            "meta": [
                {
                    "orderItemMetaId": "60f1949a-e2c8-497c-b9d4-c1ae61d20973",
                    "orderItemId": "10e64522-bc1b-4758-b8c0-14d42e0719d4",
                    "orderId": "79ccf2c7-afcf-3e49-80bd-38867c586f8f",
                    "key": "testKey",
                    "value": "Test Value",
                    "label": "Test Label",
                    "visibleInCheckout": "false",
                    "ordinal": "1",
                }
            ],
        }
    ],
    "customer": {
        "firstName": "John",
        "lastName": "Doe",
        "email": "john.doe@example.com",
        "phone": "+358123456789",
    },
    "status": "draft",
    "type": "order",
    "subscriptionId": None,
    "checkoutUrl": "http://localhost:1234/79ccf2c7-afcf-3e49-80bd-38867c586f8f",
    "receiptUrl": "http://localhost:12344/c1c55d55-4ef6-4a4c-8195-4f5022ad8ed8",
    "loggedInCheckoutUrl": "http://localhost:1234/79ccf2c7-afcf-3e49-80bd-38867c586f8f",
    "priceNet": "100",
    "priceVat": "24",
    "priceTotal": "124",
    "isValidForCheckout": True,
    "merchant": {},
}

get_order_404_response: dict[str, Any] = {"errors": [{"code": "order-not-found", "message": "Order not found"}]}

bad_request_response: dict[str, Any] = {"errors": [{"code": "bad-request", "message": "Bad request"}]}

cancel_order_response: dict[str, Any] = {
    "order": {
        "orderId": "f8477bab-26c6-38de-a74b-692e729bae05",
        "namespace": "tilanvaraus",
        "user": "657d6cfc-f048-11ec-b6f9-0ed952b261b2",
        "createdAt": "2022-11-24T05:30:18.715",
        "items": [
            {
                "merchantId": "13373e6d-85e6-4796-b1f1-caf6b67fd933",
                "orderItemId": "d975d859-d128-4b83-bb46-cad22efcf5f1",
                "orderId": "f8477bab-26c6-38de-a74b-692e729bae05",
                "productId": "d23b7c02-58a3-3333-bdee-ba238d50185b",
                "productName": "Studiohuone 1 + soittimet",
                "productLabel": None,
                "productDescription": None,
                "unit": "pcs",
                "quantity": 1,
                "rowPriceNet": "100.000000",
                "rowPriceVat": "24.00000000",
                "rowPriceTotal": "124.00000000",
                "vatPercentage": "24.00",
                "priceNet": "100.000000",
                "priceVat": "24.00000000",
                "priceGross": "124.00000000",
                "originalPriceNet": None,
                "originalPriceVat": None,
                "originalPriceGross": None,
                "periodFrequency": None,
                "periodUnit": None,
                "periodCount": None,
                "startDate": None,
                "billingStartDate": None,
                "meta": [
                    {
                        "orderItemMetaId": "3d28a712-870e-41a4-ae8d-32c04f906b0f",
                        "orderItemId": "d975d859-d128-4b83-bb46-cad22efcf5f1",
                        "orderId": "f8477bab-26c6-38de-a74b-692e729bae05",
                        "key": "namespaceProductId",
                        "value": "3bc5b647-8821-412b-89ce-2f9e88dc7d45",
                        "label": None,
                        "visibleInCheckout": "false",
                        "ordinal": "0",
                    },
                    {
                        "orderItemMetaId": "4cf984dd-65b3-4686-80c7-4fc364b41517",
                        "orderItemId": "d975d859-d128-4b83-bb46-cad22efcf5f1",
                        "orderId": "f8477bab-26c6-38de-a74b-692e729bae05",
                        "key": "reservationPeriod",
                        "value": "To 24.11.2022 05:27-05:27",
                        "label": "Varausaika",
                        "visibleInCheckout": "true",
                        "ordinal": "1",
                    },
                ],
            }
        ],
        "customer": {
            "firstName": "First",
            "lastName": "Name",
            "email": "asdasd@asdasd.fi",
            "phone": "",
        },
        "status": "cancelled",
        "type": "order",
        "subscriptionId": None,
        "invoice": None,
        "checkoutUrl": "https://localhost:1234/f8477bab-26c6-38de-a74b-692e729bae05",
        "receiptUrl": "https://localhost:1234/f8477bab-26c6-38de-a74b-692e729bae05/receiptUrl",
        "loggedInCheckoutUrl": "https://localhost:1234/profile/f8477bab-26c6-38de-a74b-692e729bae05",
        "updateCardUrl": "https://localhost:1234/f8477bab-26c6-38de-a74b-692e729bae05/update-card",
        "priceNet": "100",
        "priceVat": "24",
        "priceTotal": "124",
    },
    "cancelUrl": "https://tilavaraus.test.hel.ninja/payment/failure?orderId=f8477bab-26c6-38de-a74b-692e729bae05",
}


@patch_method(
    VerkkokauppaAPIClient.request,
    return_value=ResponseMock(status_code=201, json_data=create_order_response),
)
def test_verkkokauppa__create_order__makes_valid_request(settings: Settings) -> None:
    returned_value = VerkkokauppaAPIClient.create_order(order_params=create_order_params)

    as_mock(VerkkokauppaAPIClient.request).assert_called_with(
        method="post",
        url=settings.VERKKOKAUPPA_ORDER_API_URL + "/",
        json=create_order_params.to_json(),
        headers={"api-key": settings.VERKKOKAUPPA_API_KEY},
    )

    assert returned_value == Order.from_json(create_order_response)


@patch_method(VerkkokauppaAPIClient.request)
@patch_method(SentryLogger.log_exception)
def test_verkkokauppa__create_order__raises_exception_if_order_id_is_missing() -> None:
    return_value = create_order_response.copy()
    return_value.pop("orderId")

    as_mock(VerkkokauppaAPIClient.request).return_value = ResponseMock(status_code=201, json_data=return_value)

    with pytest.raises(CreateOrderError, match=exact("Order creation failed: Could not parse order: 'orderId'")):
        VerkkokauppaAPIClient.create_order(order_params=create_order_params)

    assert as_mock(SentryLogger.log_exception).call_count == 2


@patch_method(VerkkokauppaAPIClient.request)
@patch_method(SentryLogger.log_exception)
def test_verkkokauppa__create_order__raises_exception_if_order_id_is_invalid() -> None:
    return_value = create_order_response.copy()
    return_value["orderId"] = "invalid-id"

    as_mock(VerkkokauppaAPIClient.request).return_value = ResponseMock(status_code=201, json_data=return_value)

    with pytest.raises(
        CreateOrderError,
        match=exact("Order creation failed: Could not parse order: badly formed hexadecimal UUID string"),
    ):
        VerkkokauppaAPIClient.create_order(order_params=create_order_params)

    assert as_mock(SentryLogger.log_exception).call_count == 2


@patch_method(VerkkokauppaAPIClient.request)
@patch_method(SentryLogger.log_exception)
def test_verkkokauppa__create_order__raises_exception_if_logger_in_checkout_url_is_missing() -> None:
    return_value = create_order_response.copy()
    return_value.pop("loggedInCheckoutUrl")

    as_mock(VerkkokauppaAPIClient.request).return_value = ResponseMock(status_code=201, json_data=return_value)

    with pytest.raises(
        CreateOrderError, match=exact("Order creation failed: Could not parse order: 'loggedInCheckoutUrl'")
    ):
        VerkkokauppaAPIClient.create_order(order_params=create_order_params)

    assert as_mock(SentryLogger.log_exception).call_count == 2


@patch_method(VerkkokauppaAPIClient.request)
def test_verkkokauppa__create_order__raises_exception_if_logged_in_checkout_url_is_null() -> None:
    return_value = create_order_response.copy()
    return_value["loggedInCheckoutUrl"] = None

    as_mock(VerkkokauppaAPIClient.request).return_value = ResponseMock(status_code=201, json_data=return_value)

    with pytest.raises(CreateOrderError, match=exact("Order creation failed: Order has no checkout URL")):
        VerkkokauppaAPIClient.create_order(order_params=create_order_params)


@patch_method(VerkkokauppaAPIClient.request, side_effect=Timeout())
@patch_method(SentryLogger.log_exception)
def test_verkkokauppa__create_order__raises_exception_on_timeout() -> None:
    with pytest.raises(CreateOrderError, match=exact("Order creation failed: ")):
        VerkkokauppaAPIClient.create_order(order_params=create_order_params)

    assert as_mock(SentryLogger.log_exception).call_count == 1


@patch_method(
    VerkkokauppaAPIClient.request,
    return_value=ResponseMock(status_code=500, json_data=create_order_response),
)
@patch_method(SentryLogger.log_message)
@patch_method(SentryLogger.log_exception)
def test_verkkokauppa__create_order__raises_exception_if_status_is_500() -> None:
    with pytest.raises(
        CreateOrderError,
        match=exact("Order creation failed: GET request to VERKKOKAUPPA (http://example.com) failed with status 500."),
    ):
        VerkkokauppaAPIClient.create_order(order_params=create_order_params)

    assert as_mock(SentryLogger.log_message).call_count == 1
    assert as_mock(SentryLogger.log_exception).call_count == 1


@patch_method(
    VerkkokauppaAPIClient.request,
    return_value=ResponseMock(status_code=400, json_data=create_order_response),
)
def test_verkkokauppa__create_order__raises_exception_if_status_code_is_not_201() -> None:
    with pytest.raises(CreateOrderError, match=exact("Order creation failed: None")):
        VerkkokauppaAPIClient.create_order(order_params=create_order_params)


@patch_method(
    VerkkokauppaAPIClient.request,
    return_value=ResponseMock(status_code=201, json_data=create_subscription_order_response),
)
def test_verkkokauppa__create_subscription_order__makes_valid_request(settings: Settings) -> None:
    returned_value = VerkkokauppaAPIClient.create_subscription_order(order_params=create_subscription_order_params)

    as_mock(VerkkokauppaAPIClient.request).assert_called_with(
        method="post",
        url=settings.VERKKOKAUPPA_ORDER_API_URL + "/",
        json={
            "namespace": "tilanvaraus",
            "user": "736a63a0-9644-4d47-8ae3-cdf0535e45ec",
            "language": "fi",
            "type": "subscription",
            "invoicingDate": "2027-05-31",
            "lastValidPurchaseDateTime": "2027-03-15T23:59:00",
            "items": [],
            "customer": {
                "firstName": "Testi",
                "lastName": "Testaaja",
                "email": "testi.testaaja@example.com",
                "phone": "",
            },
        },
        headers={"api-key": settings.VERKKOKAUPPA_API_KEY},
    )

    assert returned_value.order_id == uuid.UUID("57869a32-4243-3c78-8289-3427d7cf3abb")
    assert returned_value.type == "subscription"
    assert returned_value.items == []
    assert returned_value.price_total is None
    assert returned_value.customer is None


@patch_method(
    VerkkokauppaAPIClient.request,
    return_value=ResponseMock(status_code=400, json_data=create_order_validation_error_response),
)
def test_verkkokauppa__create_subscription_order__raises_exception_on_validation_error() -> None:
    msg = (
        "Subscription order creation failed: "
        "[{'code': 'request-validation-failed', 'message': 'body.user is a required field'}]"
    )
    with pytest.raises(CreateOrderError, match=exact(msg)):
        VerkkokauppaAPIClient.create_subscription_order(order_params=create_subscription_order_params)


@patch_method(
    VerkkokauppaAPIClient.request,
    return_value=ResponseMock(status_code=500, json_data={}),
)
@patch_method(SentryLogger.log_message)
@patch_method(SentryLogger.log_exception)
def test_verkkokauppa__create_subscription_order__raises_exception_if_status_is_500() -> None:
    msg = "Subscription order creation failed: GET request to VERKKOKAUPPA (http://example.com) failed with status 500."
    with pytest.raises(CreateOrderError, match=exact(msg)):
        VerkkokauppaAPIClient.create_subscription_order(order_params=create_subscription_order_params)

    assert as_mock(SentryLogger.log_message).call_count == 1
    assert as_mock(SentryLogger.log_exception).call_count == 0


@patch_method(
    VerkkokauppaAPIClient.request,
    return_value=ResponseMock(status_code=200, json_data=get_order_response),
)
def test_verkkokauppa__get_order__makes_valid_request(settings: Settings) -> None:
    order_uuid = uuid.UUID(get_order_response["orderId"])
    returned_value = VerkkokauppaAPIClient.get_order(order_uuid=order_uuid)

    as_mock(VerkkokauppaAPIClient.request).assert_called_with(
        method="get",
        url=urljoin(settings.VERKKOKAUPPA_ORDER_API_URL, f"admin/{order_uuid}"),
        params=None,
        headers={
            "api-key": settings.VERKKOKAUPPA_API_KEY,
            "namespace": settings.VERKKOKAUPPA_NAMESPACE,
        },
    )
    assert returned_value == Order.from_json(get_order_response)


@patch_method(VerkkokauppaAPIClient.request)
@patch_method(SentryLogger.log_exception)
def test_verkkokauppa__get_order__raises_exception_if_order_id_is_missing() -> None:
    return_value = get_order_response.copy()
    order_uuid = uuid.UUID(return_value.pop("orderId"))

    as_mock(VerkkokauppaAPIClient.request).return_value = ResponseMock(status_code=200, json_data=return_value)

    with pytest.raises(GetOrderError, match=exact("Order retrieval failed: Could not parse order: 'orderId'")):
        VerkkokauppaAPIClient.get_order(order_uuid=order_uuid)

    assert as_mock(SentryLogger.log_exception).call_count == 2


@patch_method(VerkkokauppaAPIClient.request)
@patch_method(SentryLogger.log_exception)
def test_verkkokauppa__get_order_raises_exception_if_logger_in_checkout_url_is_missing() -> None:
    return_value = get_order_response.copy()
    return_value.pop("loggedInCheckoutUrl")

    as_mock(VerkkokauppaAPIClient.request).return_value = ResponseMock(status_code=200, json_data=return_value)

    with pytest.raises(
        GetOrderError, match=exact("Order retrieval failed: Could not parse order: 'loggedInCheckoutUrl'")
    ):
        VerkkokauppaAPIClient.get_order(order_uuid=return_value["orderId"])

    assert as_mock(SentryLogger.log_exception).call_count == 2


@patch_method(VerkkokauppaAPIClient.request, side_effect=Timeout())
@patch_method(SentryLogger.log_exception)
def test_verkkokauppa__get_order__raises_exception_on_timeout() -> None:
    with pytest.raises(GetOrderError, match=exact("Order retrieval failed: ")):
        VerkkokauppaAPIClient.get_order(order_uuid=get_order_response["orderId"])

    assert as_mock(SentryLogger.log_exception).call_count == 1


@patch_method(
    VerkkokauppaAPIClient.request,
    return_value=ResponseMock(status_code=404, json_data=get_order_404_response),
)
def test_verkkokauppa__get_order__returns_none_when_order_is_missing() -> None:
    order_uuid = uuid.UUID(get_order_response["orderId"])
    response = VerkkokauppaAPIClient.get_order(order_uuid=order_uuid)
    assert response is None


@patch_method(
    VerkkokauppaAPIClient.request,
    return_value=ResponseMock(status_code=400, json_data=bad_request_response),
)
def test_verkkokauppa__get_order__raises_exception_if_status_code_is_not_200() -> None:
    order_uuid = uuid.UUID(get_order_response["orderId"])

    msg = "Order retrieval failed: [{'code': 'bad-request', 'message': 'Bad request'}]"
    with pytest.raises(GetOrderError, match=exact(msg)):
        VerkkokauppaAPIClient.get_order(order_uuid=order_uuid)


@patch_method(VerkkokauppaAPIClient.request)
def test_verkkokauppa__get_order__raises_exception_if_api_key_is_missing(settings: Settings) -> None:
    settings.VERKKOKAUPPA_API_KEY = ""
    order_uuid = uuid.UUID(get_order_response["orderId"])

    msg = "One or more Verkkokauppa setting is missing. Check environment variables with VERKKOKAUPPA_* prefix"
    with pytest.raises(VerkkokauppaConfigurationError, match=exact(msg)):
        VerkkokauppaAPIClient.get_order(order_uuid=order_uuid)

    assert as_mock(VerkkokauppaAPIClient.request).call_count == 0


@patch_method(
    VerkkokauppaAPIClient.request,
    return_value=ResponseMock(status_code=200, json_data=cancel_order_response),
)
def test_verkkokauppa__cancel_order__makes_valid_request(settings: Settings) -> None:
    order_uuid = uuid.UUID(cancel_order_response["order"]["orderId"])
    user_uuid = cancel_order_response["order"]["user"]

    returned_value = VerkkokauppaAPIClient.cancel_order(order_uuid=order_uuid, user_uuid=user_uuid)

    as_mock(VerkkokauppaAPIClient.request).assert_called_with(
        method="post",
        url=urljoin(settings.VERKKOKAUPPA_ORDER_API_URL, f"{order_uuid}/cancel"),
        json=None,
        headers={
            "api-key": settings.VERKKOKAUPPA_API_KEY,
            "user": user_uuid,
        },
    )

    assert returned_value == Order.from_json(cancel_order_response["order"])


@patch_method(VerkkokauppaAPIClient.request, return_value=ResponseMock(status_code=404, json_data={}))
def test_verkkokauppa__cancel_order__returns_none_if_order_is_not_found() -> None:
    order_uuid = uuid.UUID(cancel_order_response["order"]["orderId"])
    user_uuid = cancel_order_response["order"]["user"]

    order = VerkkokauppaAPIClient.cancel_order(order_uuid=order_uuid, user_uuid=user_uuid)
    assert order is None


@patch_method(VerkkokauppaAPIClient.request)
def test_verkkokauppa__cancel_order__raises_exception_if_user_uuid_is_missing() -> None:
    order_uuid = uuid.UUID(cancel_order_response["order"]["orderId"])

    with pytest.raises(CancelOrderError, match=exact("Order cancellation failed: Order has no user UUID")):
        VerkkokauppaAPIClient.cancel_order(order_uuid=order_uuid, user_uuid=None)

    assert as_mock(VerkkokauppaAPIClient.request).call_count == 0


@patch_method(VerkkokauppaAPIClient.request, return_value=ResponseMock(status_code=500, json_data={}, method="POST"))
@patch_method(SentryLogger.log_message)
@patch_method(SentryLogger.log_exception)
def test_verkkokauppa__cancel_order__raises_exception_on_500_status() -> None:
    order_uuid = uuid.UUID(cancel_order_response["order"]["orderId"])
    user_uuid = cancel_order_response["order"]["user"]

    with pytest.raises(CancelOrderError) as ex:
        VerkkokauppaAPIClient.cancel_order(order_uuid=order_uuid, user_uuid=user_uuid)

    err_msg = "Order cancellation failed: POST request to VERKKOKAUPPA (http://example.com) failed with status 500."
    assert str(ex.value) == err_msg
    assert as_mock(SentryLogger.log_message).call_count == 1
    assert as_mock(SentryLogger.log_exception).call_count == 1


@patch_method(
    VerkkokauppaAPIClient.request,
    return_value=ResponseMock(status_code=400, json_data=bad_request_response),
)
def test_verkkokauppa__cancel_order__raises_exception_if_status_code_is_not_200() -> None:
    order_uuid = uuid.UUID(cancel_order_response["order"]["orderId"])
    user_uuid = cancel_order_response["order"]["user"]

    msg = "Order cancellation failed: [{'code': 'bad-request', 'message': 'Bad request'}]"
    with pytest.raises(CancelOrderError, match=exact(msg)):
        VerkkokauppaAPIClient.cancel_order(order_uuid=order_uuid, user_uuid=user_uuid)
