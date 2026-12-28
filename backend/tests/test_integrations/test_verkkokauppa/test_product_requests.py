import uuid

import pytest
from django.conf import settings
from requests import Timeout

from tilavarauspalvelu.integrations.sentry import SentryLogger
from tilavarauspalvelu.integrations.verkkokauppa.product.exceptions import (
    CreateOrUpdateAccountingError,
    CreateProductError,
)
from tilavarauspalvelu.integrations.verkkokauppa.product.types import (
    Accounting,
    CreateOrUpdateAccountingParams,
    CreateProductParams,
    Product,
    ProductInvoicingParams,
)
from tilavarauspalvelu.integrations.verkkokauppa.verkkokauppa_api_client import VerkkokauppaAPIClient

from tests.helpers import ResponseMock, as_mock, exact, patch_method

create_product_params = CreateProductParams(
    namespace="test-namespace",
    namespace_entity_id="test-namespace-entity-id",
    merchant_id="be4154c7-9f66-4625-998b-18abac4ecae7",
)


create_or_update_account_params = CreateOrUpdateAccountingParams(
    vat_code="AB",
    internal_order="1234567890",
    project="2222222",
    operation_area="333333",
    company_code="4444",
    main_ledger_account="555555",
    balance_profit_center="2983300",
    product_invoicing=ProductInvoicingParams(
        sales_org="2900",
        sales_office="2911",
        material="12345678",
        order_type="ZTY1",
    ),
)


create_product_response = {
    "productId": "306ab20a-6b30-3ce3-95e8-fef818e6c30e",
    "namespace": "test-namespace",
    "namespaceEntityId": "test-namespace-entity-id",
    "merchantId": "be4154c7-9f66-4625-998b-18abac4ecae7",
}


create_or_update_accounting_response = {
    "productId": "0bd382a0-d79f-44c8-b3c6-8617bf72ebd5",
    "vatCode": "AB",
    "internalOrder": "1234567890",
    "project": "2222222",
    "operationArea": "333333",
    "companyCode": "4444",
    "mainLedgerAccount": "555555",
    "balanceProfitCenter": "666666",
}

bad_request_response = {"errors": [{"code": "bad-request", "message": "Bad request"}]}


@patch_method(VerkkokauppaAPIClient.request)
def test__create_product__makes_valid_request() -> None:
    as_mock(VerkkokauppaAPIClient.request).return_value = ResponseMock(
        status_code=201, json_data=create_product_response
    )

    response = VerkkokauppaAPIClient.create_product(params=create_product_params)

    as_mock(VerkkokauppaAPIClient.request).assert_called_with(
        method="post",
        url=settings.VERKKOKAUPPA_PRODUCT_API_URL + "/",
        json=create_product_params.to_json(),
        headers={"api-key": settings.VERKKOKAUPPA_API_KEY},
    )

    assert response == Product.from_json(create_product_response)


@patch_method(VerkkokauppaAPIClient.request)
def test__create_product__raises_exception_if_product_id_is_missing() -> None:
    response = create_product_response.copy()
    response.pop("productId")
    as_mock(VerkkokauppaAPIClient.request).return_value = ResponseMock(status_code=201, json_data=response)

    with pytest.raises(CreateProductError, match=exact("Product creation failed: Could not parse product")):
        VerkkokauppaAPIClient.create_product(params=create_product_params)


@patch_method(VerkkokauppaAPIClient.request)
def test__create_product__raises_exception_if_product_id_is_invalid() -> None:
    response = create_product_response.copy()
    response["productId"] = "invalid-id"
    as_mock(VerkkokauppaAPIClient.request).return_value = ResponseMock(status_code=201, json_data=response)

    with pytest.raises(CreateProductError, match=exact("Product creation failed: Could not parse product")):
        VerkkokauppaAPIClient.create_product(params=create_product_params)


@patch_method(VerkkokauppaAPIClient.request)
@patch_method(SentryLogger.log_message)
def test__create_product__raises_exception_if_status_code_is_not_201() -> None:
    response = {"errors": [{"code": "mock-error", "message": "Error Message"}]}
    as_mock(VerkkokauppaAPIClient.request).return_value = ResponseMock(status_code=500, json_data=response)

    msg = "Product creation failed: GET request to VERKKOKAUPPA (http://example.com) failed with status 500."
    with pytest.raises(CreateProductError, match=exact(msg)):
        VerkkokauppaAPIClient.create_product(params=create_product_params)

    assert as_mock(SentryLogger.log_message).call_count == 1


@patch_method(
    VerkkokauppaAPIClient.request,
    return_value=ResponseMock(status_code=400, json_data=bad_request_response),
)
def test__create_product__raises_exception_on_client_error_status_code() -> None:
    msg = "Product creation failed: [{'code': 'bad-request', 'message': 'Bad request'}]"
    with pytest.raises(CreateProductError, match=exact(msg)):
        VerkkokauppaAPIClient.create_product(params=create_product_params)


@patch_method(VerkkokauppaAPIClient.request, side_effect=Timeout())
def test__create_product__raises_exception_on_timeout() -> None:
    with pytest.raises(CreateProductError, match=exact("Product creation failed: ")):
        VerkkokauppaAPIClient.create_product(params=create_product_params)


@patch_method(VerkkokauppaAPIClient.request)
def test__create_or_update__account_makes_valid_request() -> None:
    as_mock(VerkkokauppaAPIClient.request).return_value = ResponseMock(
        status_code=201, json_data=create_or_update_accounting_response
    )

    response = VerkkokauppaAPIClient.create_or_update_accounting(
        product_uuid=uuid.UUID("0bd382a0-d79f-44c8-b3c6-8617bf72ebd5"),
        params=create_or_update_account_params,
    )

    as_mock(VerkkokauppaAPIClient.request).assert_called_with(
        method="post",
        url=settings.VERKKOKAUPPA_PRODUCT_API_URL + "/0bd382a0-d79f-44c8-b3c6-8617bf72ebd5/accounting",
        json=create_or_update_account_params.to_json(),
        headers={
            "api-key": settings.VERKKOKAUPPA_API_KEY,
            "namespace": settings.VERKKOKAUPPA_NAMESPACE,
        },
    )

    assert response == Accounting.from_json(create_or_update_accounting_response)


@patch_method(VerkkokauppaAPIClient.request)
@patch_method(SentryLogger.log_message)
def test__create_or_update_accounting__raises_exception_if_status_code_is_not_201() -> None:
    as_mock(VerkkokauppaAPIClient.request).return_value = ResponseMock(
        status_code=500,
        json_data={"errors": [{"code": "mock-error", "message": "Error Message"}]},
    )

    msg = (
        "Creating or updating accounting failed: "
        "GET request to VERKKOKAUPPA (http://example.com) failed with status 500."
    )
    with pytest.raises(CreateOrUpdateAccountingError, match=exact(msg)):
        VerkkokauppaAPIClient.create_or_update_accounting(
            product_uuid=uuid.UUID("0bd382a0-d79f-44c8-b3c6-8617bf72ebd5"),
            params=create_or_update_account_params,
        )

    assert as_mock(SentryLogger.log_message).call_count == 1


@patch_method(
    VerkkokauppaAPIClient.request,
    return_value=ResponseMock(status_code=400, json_data=bad_request_response),
)
def test__create_or_update_accounting__raises_exception_on_client_error_status_code() -> None:
    msg = "Creating or updating accounting failed: [{'code': 'bad-request', 'message': 'Bad request'}]"
    with pytest.raises(CreateOrUpdateAccountingError, match=exact(msg)):
        VerkkokauppaAPIClient.create_or_update_accounting(
            product_uuid=uuid.UUID("0bd382a0-d79f-44c8-b3c6-8617bf72ebd5"),
            params=create_or_update_account_params,
        )


@patch_method(VerkkokauppaAPIClient.request, side_effect=Timeout())
def test__create_or_update_accounting__raises_exception_on_timeout() -> None:
    with pytest.raises(CreateOrUpdateAccountingError, match=exact("Creating or updating accounting failed: ")):
        VerkkokauppaAPIClient.create_or_update_accounting(
            product_uuid=uuid.UUID("0bd382a0-d79f-44c8-b3c6-8617bf72ebd5"),
            params=create_or_update_account_params,
        )
