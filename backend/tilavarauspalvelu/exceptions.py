from utils.external_service.errors import ExternalServiceError


class ApplicationRoundExporterError(Exception):
    """Error when exporting application round data"""


class ApplicationRoundResetError(Exception):
    """Error when resetting application round"""


class ApplicationSubscriptionConfirmError(Exception):
    """Error when an application subscription cannot be confirmed"""


class ApplicationDoesNotRequireConfirmationError(ApplicationSubscriptionConfirmError):
    """Error when confirming the subscription of an application that does not require confirmation"""


class ApplicationSubscriptionCancelledError(ApplicationSubscriptionConfirmError):
    """Error when confirming a cancelled application subscription"""


class ApplicationSubscriptionOrderCreationError(Exception):
    """Error when the webshop order for an application subscription cannot be created"""


class ApplicationSubscriptionOrderCancellationError(Exception):
    """Error when the webshop order for an application subscription cannot be cancelled"""


class DataCreationError(Exception):
    """Error when creating test data"""


class EmailTypeNotFoundError(Exception):
    """Error when an email type with the given value does not exist"""


class FirstReservableTimeError(Exception):
    """Error when calculating first reservable time"""


class FrontendQueryError(Exception):
    """Error when a frontend query cannot be defragmented"""


class HaukiAPIError(ExternalServiceError):
    """Request succeeded but Hauki API returned an error"""


class HaukiConfigurationError(ExternalServiceError):
    """Hauki API settings are not configured correctly"""


class InvalidPaymentTypeError(Exception):
    """Error when a payment order cannot be created with the given payment type"""


class InvalidPriceError(Exception):
    """Error when a value that is not a number is formatted as a price"""


class MissingValueError(Exception):
    """Error when a value is missing, although earlier code ensures that it exists"""


class PDFRenderingError(Exception):
    """Error when rendering PDF"""


class PriceCalculationError(Exception):
    """Error when a price cannot be calculated for a reservation"""


class ApplicationRoundPricingGroupsMixedError(PriceCalculationError):
    """Error when only some reservation units of an application round have a pricing group"""


class ReservationOrderCreationError(Exception):
    """Error when the webshop order for a reservation cannot be created"""


class ReservableTimeSpanClientError(Exception):
    """Error in reservable time span client"""


class ReservableTimeSpanClientValueError(ReservableTimeSpanClientError):
    """Error in reservable time span client when given values are invalid"""


class ReservableTimeSpanClientNothingToDoError(ReservableTimeSpanClientError):
    """Error in reservable time span client when there is nothing to do"""


class TaxLevelHasNoRateError(Exception):
    """Error when a tax level has no rate on a date"""


class TimeSpanElementError(Exception):
    """Error when dealing with time span elements"""


class TPRekImportError(Exception):
    """Error when importing TPRek data"""


class UnhandledChoiceError(Exception):
    """Error when the code does not handle a value of a choice or an enum"""
