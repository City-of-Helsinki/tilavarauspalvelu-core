import uuid
from typing import TYPE_CHECKING, Any

from django.conf import settings
from django.core.exceptions import ValidationError
from django.http import Http404, HttpResponse, HttpResponseRedirect
from django.views.generic import TemplateView

from tilavarauspalvelu.enums import ApplicationSubscriptionStatus, OrderStatus, PaymentType
from tilavarauspalvelu.exceptions import ApplicationSubscriptionConfirmError
from tilavarauspalvelu.models import ApplicationSubscription, PaymentOrder
from utils.date_utils import local_datetime, utc_datetime

if TYPE_CHECKING:
    from django.http import HttpRequest

__all__ = [
    "MockVerkkokauppaView",
]


class MockVerkkokauppaView(TemplateView):
    template_name = "mock_verkkokauppa/index.html"

    def get_order(self, order_uuid: str | None) -> PaymentOrder | ApplicationSubscription:
        if order_uuid is None:
            msg = "Order UUID is missing."
            raise Http404(msg)

        try:
            payment_order = PaymentOrder.objects.filter(remote_id=order_uuid).first()
            if payment_order is not None:
                return payment_order

            application_subscription = ApplicationSubscription.objects.filter(remote_id=order_uuid).first()
        except (ValueError, ValidationError) as error:
            msg = "Order UUID is invalid."
            raise Http404(msg) from error

        if application_subscription is None:
            msg = "Order not found."
            raise Http404(msg)

        return application_subscription

    def handle_payment_success(self, payment_order: PaymentOrder) -> None:
        if payment_order.payment_type == PaymentType.ONLINE_OR_INVOICE:
            payment_order.status = OrderStatus.PAID_BY_INVOICE
        else:
            payment_order.status = OrderStatus.PAID

        payment_order.payment_id = str(uuid.uuid4())
        payment_order.processed_at = local_datetime()
        payment_order.save(update_fields=["status", "processed_at", "payment_id"])

        # Update the reservation state to CONFIRMED
        payment_order.actions.complete_payment()

    def get_context_data(self, **kwargs: Any) -> dict[str, Any]:
        context = super().get_context_data(**kwargs)
        order = self.get_order(order_uuid=kwargs.get("order_uuid"))

        if isinstance(order, ApplicationSubscription):
            context["application_subscription"] = order
            context["application"] = order.application
            return context

        context["payment_order"] = order
        context["reservation"] = order.reservation
        return context

    def post(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseRedirect | HttpResponse:
        order = self.get_order(order_uuid=kwargs.get("order_uuid"))
        frontend_url = settings.MOCK_VERKKOKAUPPA_FRONTEND_URL.strip("/")

        if "payment_success" in request.POST:
            if isinstance(order, ApplicationSubscription):
                # The webshop order is valid until the confirmation deadline of the round.
                confirmation_deadline = order.application.application_round.confirmation_deadline
                if confirmation_deadline is not None and confirmation_deadline <= utc_datetime():
                    return HttpResponse("Order has expired.", status=400)

                # The real webshop does not let the customer pay a paid order again.
                if order.status == ApplicationSubscriptionStatus.CONFIRMED:
                    return HttpResponse("Order is already paid.", status=400)

                try:
                    order.actions.confirm(subscription_id=uuid.uuid4())
                except ApplicationSubscriptionConfirmError as error:
                    return HttpResponse(str(error), status=400)
            else:
                self.handle_payment_success(payment_order=order)

            return HttpResponseRedirect(f"{frontend_url}/success?orderId={order.remote_id}")

        if "payment_cancelled" in request.POST:
            # The cancel page on the frontend deletes a reservation that waits for payment.
            # An application subscription stays in draft, so the applicant can try again until the deadline.
            return HttpResponseRedirect(f"{frontend_url}/reservation/cancel?orderId={order.remote_id}")

        return HttpResponse("Invalid POST request.", 400)
