from typing import Any

# Recorded from the webshop test environment on 2026-12-10.
# The order has no items. The test webshop does not save the subscription type yet, so "type" is "order".
create_subscription_order_response: dict[str, Any] = {
    "orderId": "57869a32-4243-3c78-8289-3427d7cf3abb",
    "namespace": "tilanvaraus_dev",
    "user": "736a63a0-9644-4d47-8ae3-cdf0535e45ec",
    "createdAt": "2026-12-10T10:58:27.935",
    "items": [],
    "status": "draft",
    "type": "order",
    "subscriptionId": None,
    "invoice": None,
    "checkoutUrl": (
        "https://checkout-test.test.hel.ninja/57869a32-4243-3c78-8289-3427d7cf3abb"
        "?user=736a63a0-9644-4d47-8ae3-cdf0535e45ec"
    ),
    "receiptUrl": (
        "https://checkout-test.test.hel.ninja/57869a32-4243-3c78-8289-3427d7cf3abb/receipt"
        "?user=736a63a0-9644-4d47-8ae3-cdf0535e45ec"
    ),
    "loggedInCheckoutUrl": "https://checkout-test.test.hel.ninja/profile/57869a32-4243-3c78-8289-3427d7cf3abb",
    "updateCardUrl": (
        "https://checkout-test.test.hel.ninja/57869a32-4243-3c78-8289-3427d7cf3abb/update-card"
        "?user=736a63a0-9644-4d47-8ae3-cdf0535e45ec"
    ),
    "flowSteps": None,
    "paymentMethod": None,
    "incrementId": 1000008766,
    "lastValidPurchaseDateTime": "2026-12-17T12:58:27.000Z",
    "paymentFilters": [],
}

# Recorded from the webshop test environment on 2026-12-10, for a subscription order without "user".
create_order_validation_error_response: dict[str, Any] = {
    "errors": [
        {
            "code": "request-validation-failed",
            "message": "body.user is a required field",
        },
    ],
}
