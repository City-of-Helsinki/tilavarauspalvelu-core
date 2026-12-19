from tilavarauspalvelu.integrations.verkkokauppa.exceptions import VerkkokauppaError


class PaymentError(VerkkokauppaError):
    pass


class ParsePaymentError(PaymentError):
    pass


class GetPaymentError(PaymentError):
    pass


class ParseRefundError(PaymentError):
    pass


class RefundPaymentError(PaymentError):
    pass


class OrderAlreadyRefundedError(RefundPaymentError):
    pass


class GetRefundStatusError(PaymentError):
    pass


class ParseRefundStatusError(PaymentError):
    pass
