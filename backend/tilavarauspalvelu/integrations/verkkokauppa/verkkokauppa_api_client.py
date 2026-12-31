from typing import TYPE_CHECKING, Any

from django.conf import settings
from requests import RequestException
from rest_framework.status import HTTP_200_OK, HTTP_201_CREATED, HTTP_404_NOT_FOUND, HTTP_500_INTERNAL_SERVER_ERROR

from tilavarauspalvelu.integrations.sentry import SentryLogger
from tilavarauspalvelu.integrations.verkkokauppa import constants as verkkokauppa_constants
from tilavarauspalvelu.integrations.verkkokauppa.exceptions import VerkkokauppaConfigurationError
from tilavarauspalvelu.integrations.verkkokauppa.merchants.exceptions import (
    CreateMerchantError,
    GetMerchantError,
    ParseMerchantError,
    ParseMerchantInfoError,
    UpdateMerchantError,
)
from tilavarauspalvelu.integrations.verkkokauppa.merchants.types import Merchant, MerchantInfo
from tilavarauspalvelu.integrations.verkkokauppa.order.exceptions import (
    CancelOrderError,
    CreateOrderError,
    GetOrderError,
    ParseOrderError,
)
from tilavarauspalvelu.integrations.verkkokauppa.order.types import Order
from tilavarauspalvelu.integrations.verkkokauppa.payment.exceptions import (
    GetPaymentError,
    GetRefundStatusError,
    OrderAlreadyRefundedError,
    ParsePaymentError,
    ParseRefundError,
    ParseRefundStatusError,
    RefundPaymentError,
)
from tilavarauspalvelu.integrations.verkkokauppa.payment.types import Payment, Refund, RefundStatusResult
from tilavarauspalvelu.integrations.verkkokauppa.product.exceptions import (
    CreateOrUpdateAccountingError,
    CreateProductError,
    ParseAccountingError,
    ParseProductError,
)
from tilavarauspalvelu.integrations.verkkokauppa.product.types import Accounting, Product
from utils.external_service.base_external_service_client import BaseExternalServiceClient
from utils.external_service.errors import ExternalServiceError

if TYPE_CHECKING:
    import uuid

    from requests import Response

    from tilavarauspalvelu.integrations.verkkokauppa.merchants.types import CreateMerchantParams, UpdateMerchantParams
    from tilavarauspalvelu.integrations.verkkokauppa.order.types import CreateOrderParams, CreateSubscriptionOrderParams
    from tilavarauspalvelu.integrations.verkkokauppa.product.types import (
        CreateOrUpdateAccountingParams,
        CreateProductParams,
    )

__all__ = [
    "VerkkokauppaAPIClient",
]


class VerkkokauppaAPIClient(BaseExternalServiceClient):
    SERVICE_NAME = "Verkkokauppa"
    REQUEST_TIMEOUT_SECONDS = verkkokauppa_constants.REQUEST_TIMEOUT_SECONDS

    #########
    # Order #
    #########
    # https://checkout-test-api.test.hel.ninja/v1/order/docs/swagger-ui/

    @classmethod
    def get_order(cls, *, order_uuid: uuid.UUID) -> Order | None:
        action_fail = "Order retrieval failed"
        url = f"{settings.VERKKOKAUPPA_ORDER_API_URL}/admin/{order_uuid}"

        try:
            response = cls.get(
                url=url,
                headers={"namespace": settings.VERKKOKAUPPA_NAMESPACE},
            )
            response_json = cls.response_json(response)

            if response.status_code == HTTP_404_NOT_FOUND:
                return None

            if response.status_code != HTTP_200_OK:
                msg = f"{action_fail}: {response_json.get('errors')}"
                raise GetOrderError(msg)

            return Order.from_json(response_json)

        except (RequestException, ExternalServiceError, ParseOrderError) as error:
            SentryLogger.log_exception(error, details=f"{action_fail}.", order_id=order_uuid)
            msg = f"{action_fail}: {error!s}"
            raise GetOrderError(msg) from error

    @classmethod
    def create_order(cls, *, order_params: CreateOrderParams) -> Order:
        action_fail = "Order creation failed"
        url = f"{settings.VERKKOKAUPPA_ORDER_API_URL}/"

        try:
            response = cls.post(
                url=url,
                json=order_params.to_json(),
            )
            response_json = cls.response_json(response)

            if response.status_code != HTTP_201_CREATED:
                msg = f"{action_fail}: {response_json.get('errors')}"
                raise CreateOrderError(msg)

            order = Order.from_json(response_json)

        except (RequestException, ExternalServiceError, ParseOrderError) as error:
            SentryLogger.log_exception(error, details=f"{action_fail}.", order_params=order_params)
            msg = f"{action_fail}: {error!s}"
            raise CreateOrderError(msg) from error

        if order.checkout_url is None:
            msg = f"{action_fail}: Order has no checkout URL"
            raise CreateOrderError(msg)

        return order

    @classmethod
    def create_subscription_order(cls, *, order_params: CreateSubscriptionOrderParams) -> Order:
        action_fail = "Subscription order creation failed"
        url = f"{settings.VERKKOKAUPPA_ORDER_API_URL}/"

        try:
            response = cls.post(
                url=url,
                json=order_params.to_json(),
            )
            response_json = cls.response_json(response)

            if response.status_code != HTTP_201_CREATED:
                msg = f"{action_fail}: {response_json.get('errors')}"
                raise CreateOrderError(msg)

            order = Order.from_json(response_json)

        except (RequestException, ExternalServiceError, ParseOrderError) as error:
            # The caller logs the error to Sentry with the application.
            msg = f"{action_fail}: {error!s}"
            raise CreateOrderError(msg) from error

        if order.checkout_url is None:
            msg = f"{action_fail}: Order has no checkout URL"
            raise CreateOrderError(msg)

        return order

    @classmethod
    def cancel_order(cls, *, order_uuid: uuid.UUID, user_uuid: uuid.UUID | None) -> Order | None:
        action_fail = "Order cancellation failed"
        url = f"{settings.VERKKOKAUPPA_ORDER_API_URL}/{order_uuid}/cancel"

        if user_uuid is None:
            msg = f"{action_fail}: Order has no user UUID"
            raise CancelOrderError(msg)

        try:
            response = cls.post(
                url=url,
                headers={"user": str(user_uuid)},
            )
            response_json = cls.response_json(response)

            if response.status_code == HTTP_404_NOT_FOUND:
                return None

            if response.status_code != HTTP_200_OK:
                msg = f"{action_fail}: {response_json.get('errors')}"
                raise CancelOrderError(msg)

            return Order.from_json(response_json["order"])

        except (RequestException, ExternalServiceError, ParseOrderError) as error:
            SentryLogger.log_exception(error, details=f"{action_fail}.", order_id=order_uuid)
            msg = f"{action_fail}: {error!s}"
            raise CancelOrderError(msg) from error

    ###########
    # Payment #
    ###########
    # https://checkout-test-api.test.hel.ninja/v1/payment/docs/swagger-ui/

    @classmethod
    def get_payment(cls, *, order_uuid: uuid.UUID) -> Payment | None:
        action_fail = "Payment retrieval failed"
        url = f"{settings.VERKKOKAUPPA_PAYMENT_API_URL}/admin/{order_uuid}"

        try:
            response = cls.get(
                url=url,
                headers={"namespace": settings.VERKKOKAUPPA_NAMESPACE},
            )
            response_json = cls.response_json(response)

            if response.status_code == HTTP_404_NOT_FOUND:
                return None

            if response.status_code != HTTP_200_OK:
                msg = f"{action_fail}: {response_json.get('errors')}"
                raise GetPaymentError(msg)

            return Payment.from_json(response_json)

        except (RequestException, ExternalServiceError, ParsePaymentError) as error:
            raise GetPaymentError(action_fail) from error

    @classmethod
    def get_refund_status(cls, *, order_uuid: uuid.UUID) -> RefundStatusResult | None:
        action_fail = "Payment refund status retrieval failed"
        url = f"{settings.VERKKOKAUPPA_PAYMENT_API_URL}/admin/refund-payment/{order_uuid}"

        try:
            response = cls.get(
                url=url,
                headers={"namespace": settings.VERKKOKAUPPA_NAMESPACE},
            )
            response_json = cls.response_json(response)

            if response.status_code == HTTP_404_NOT_FOUND:
                return None

            if response.status_code != HTTP_200_OK:
                msg = f"{action_fail}: {response_json.get('errors')}"
                raise GetRefundStatusError(msg)

            return RefundStatusResult.from_json(response_json)

        except (RequestException, ExternalServiceError, ParseRefundStatusError) as error:
            msg = f"{action_fail}: {error!s}"
            raise GetRefundStatusError(msg) from error

    @classmethod
    def refund_order(cls, *, order_uuid: uuid.UUID) -> Refund:
        action_fail = "Payment refund failed"
        url = f"{settings.VERKKOKAUPPA_PAYMENT_API_URL}/refund/instant/{order_uuid}"

        try:
            response = cls.post(
                url=url,
                headers={"namespace": settings.VERKKOKAUPPA_NAMESPACE},
            )
            response_json = cls.response_json(response)

            if response.status_code > HTTP_200_OK:
                SentryLogger.log_message(
                    message=f"Call to Payment Experience API refund endpoint failed with status {response.status_code}",
                    details=f"Response body: {response.text}",
                    level="error",
                )
                msg = f"{action_fail}: problem with upstream service"
                raise RefundPaymentError(msg)

            refund_count = len(response_json["refunds"]) if "refunds" in response_json else 0
            if refund_count == 1:
                return Refund.from_json(response_json["refunds"][0])

            # Webshop rejects a new refund when the order items have already been refunded.
            if refund_count == 0 and cls._is_already_refunded_error(response_json):
                msg = f"{action_fail}: order '{order_uuid}' has already been refunded"
                raise OrderAlreadyRefundedError(msg)

            SentryLogger.log_message(
                message="Call to Payment Experience API refund endpoint failed, wrong amount of refunds in response.",
                details=f"Response contains {refund_count} refunds instead of one. Response body: {response.text}",
                level="error",
            )
            msg = f"Refund response refund count expected to be 1 but was {refund_count}"
            raise RefundPaymentError(msg)

        except (RequestException, ExternalServiceError, ParseRefundError) as error:
            SentryLogger.log_exception(error, details=action_fail, order_id=order_uuid)
            msg = f"{action_fail}: {error!s}"
            raise RefundPaymentError(msg) from error

    @staticmethod
    def _is_already_refunded_error(response_json: dict[str, Any]) -> bool:
        errors = response_json.get("errors") or []
        return any(
            error.get("code") == "request-validation-failed"
            and "refunded quantity" in error.get("message", "")
            and "cannot exceed" in error.get("message", "")
            for error in errors
        )

    ############
    # Merchant #
    ############
    # https://checkout-test-api.test.hel.ninja/v1/merchant/docs/swagger-ui/

    @classmethod
    def get_merchant(cls, *, merchant_uuid: uuid.UUID) -> MerchantInfo | None:
        action_fail = f"Fetching merchant {merchant_uuid} failed"
        url = f"{settings.VERKKOKAUPPA_MERCHANT_API_URL}/{settings.VERKKOKAUPPA_NAMESPACE}/{merchant_uuid}"

        try:
            response = cls.get(url=url)
            response_json = cls.response_json(response)

            if response.status_code == HTTP_404_NOT_FOUND:
                return None

            if response.status_code != HTTP_200_OK:
                msg = f"{action_fail}: {response_json.get('errors')}"
                raise GetMerchantError(msg)

            return MerchantInfo.from_json(response_json)
        except (RequestException, ExternalServiceError, ParseMerchantInfoError) as error:
            msg = f"{action_fail}: {error!s}"
            raise GetMerchantError(msg) from error

    @classmethod
    def create_merchant(cls, *, params: CreateMerchantParams) -> Merchant:
        action_fail = "Merchant creation failed"
        url = f"{settings.VERKKOKAUPPA_MERCHANT_API_URL}/create/merchant/{settings.VERKKOKAUPPA_NAMESPACE}"

        try:
            response = cls.post(
                url=url,
                json=params.to_json(),
            )
            response_json = cls.response_json(response)

            if response.status_code != HTTP_201_CREATED:
                msg = f"{action_fail}: {response_json.get('errors')}"
                raise CreateMerchantError(msg)

            return Merchant.from_json(response_json)

        except (RequestException, ExternalServiceError, ParseMerchantError) as error:
            raise CreateMerchantError(action_fail) from error

    @classmethod
    def update_merchant(cls, *, merchant_uuid: uuid.UUID, params: UpdateMerchantParams) -> Merchant:
        action_fail = "Merchant update failed"
        url = (
            f"{settings.VERKKOKAUPPA_MERCHANT_API_URL}/"
            f"update/merchant/{settings.VERKKOKAUPPA_NAMESPACE}/{merchant_uuid}"
        )

        try:
            response = cls.post(
                url=url,
                json=params.to_json(),
            )
            response_json = cls.response_json(response)

            if response.status_code == HTTP_404_NOT_FOUND:
                msg = f"{action_fail}: merchant {merchant_uuid} not found"
                raise UpdateMerchantError(msg)

            if response.status_code != HTTP_200_OK:
                msg = f"{action_fail}: {response_json.get('errors')}"
                raise UpdateMerchantError(msg)

            return Merchant.from_json(response_json)

        except (RequestException, ExternalServiceError, ParseMerchantError) as error:
            raise UpdateMerchantError(action_fail) from error

    ###########
    # Product #
    ###########
    # https://checkout-test-api.test.hel.ninja/v1/product/docs/swagger-ui/

    @classmethod
    def create_product(cls, *, params: CreateProductParams) -> Product:
        action_fail = "Product creation failed"
        url = f"{settings.VERKKOKAUPPA_PRODUCT_API_URL}/"

        try:
            response = cls.post(
                url=url,
                json=params.to_json(),
            )
            response_json = cls.response_json(response)

            if response.status_code != HTTP_201_CREATED:
                msg = f"{action_fail}: {response_json.get('errors')}"
                raise CreateProductError(msg)

            return Product.from_json(response_json)

        except (RequestException, ExternalServiceError, ParseProductError) as error:
            msg = f"{action_fail}: {error}"
            raise CreateProductError(msg) from error

    @classmethod
    def create_or_update_accounting(
        cls,
        *,
        product_uuid: uuid.UUID,
        params: CreateOrUpdateAccountingParams,
    ) -> Accounting:
        """
        Be aware that this endpoint allows creating accounting data for products that
        do not exist. This is intentional, since in some uses cases there is a need
        to create accounting information before product information.

        It is up to us to make sure that the product exists, as otherwise payments will fail.
        """
        action_fail = "Creating or updating accounting failed"
        url = f"{settings.VERKKOKAUPPA_PRODUCT_API_URL}/{product_uuid}/accounting"

        try:
            response = cls.post(
                url=url,
                json=params.to_json(),
                headers={"namespace": settings.VERKKOKAUPPA_NAMESPACE},
            )
            response_json = cls.response_json(response)

            if response.status_code != HTTP_201_CREATED:
                msg = f"{action_fail}: {response_json.get('errors')}"
                raise CreateOrUpdateAccountingError(msg)

            return Accounting.from_json(response_json)

        except (RequestException, ExternalServiceError, ParseAccountingError) as error:
            msg = f"{action_fail}: {error}"
            raise CreateOrUpdateAccountingError(msg) from error

    ##################
    # Helper methods #
    ##################

    @staticmethod
    def _validate_env_variables() -> None:
        if (
            not settings.VERKKOKAUPPA_PRODUCT_API_URL
            or not settings.VERKKOKAUPPA_ORDER_API_URL
            or not settings.VERKKOKAUPPA_PAYMENT_API_URL
            or not settings.VERKKOKAUPPA_MERCHANT_API_URL
            or not settings.VERKKOKAUPPA_API_KEY
            or not settings.VERKKOKAUPPA_NAMESPACE
        ):
            raise VerkkokauppaConfigurationError

    @classmethod
    def _get_headers(cls, headers: dict[str, Any] | None) -> dict[str, Any]:
        """Add the API key to all request headers."""
        cls._validate_env_variables()

        return {
            "api-key": settings.VERKKOKAUPPA_API_KEY,
            **(headers or {}),  # Allow adding extra headers
        }

    @classmethod
    def handle_500_error(cls, response: Response) -> None:
        """
        API documentation says that these error codes should are associated with status 404, but in reality the API
        returns a status 500 with these error codes. They have plans to fix this, but just to avoid breaking things
        with unnoticed changes we are converting these 500 status codes to the correct 404 instead.
        This handling can be removed after webshop API is fixed.
        """
        false_500_error_codes = ["failed-to-get-payment-for-order", "failed-to-get-refund-payment-for-order"]

        if response.status_code == HTTP_500_INTERNAL_SERVER_ERROR:
            response_json = cls.response_json(response)
            errors = response_json.get("errors", [])
            if len(errors) > 0 and errors[0].get("code") in false_500_error_codes:
                response.status_code = 404
                return

        super().handle_500_error(response)
