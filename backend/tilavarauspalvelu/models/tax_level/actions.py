import dataclasses
from typing import TYPE_CHECKING

from rest_framework.exceptions import ValidationError

from tilavarauspalvelu.typing import error_codes

if TYPE_CHECKING:
    import datetime
    from decimal import Decimal

    from .model import TaxLevel


__all__ = [
    "TaxLevelActions",
]


@dataclasses.dataclass(slots=True, frozen=True)
class TaxLevelActions:
    tax_level: TaxLevel

    def get_percentage(self, *, on_date: datetime.date) -> Decimal:
        """Get the tax percentage of the rate that is in effect on the given date."""
        # Filter in Python, so that prefetched rates are used.
        effective_rates = [rate for rate in self.tax_level.rates.all() if rate.begins <= on_date]
        rate = max(effective_rates, key=lambda rate: rate.begins, default=None)
        if rate is None:
            msg = f"Tax level '{self.tax_level}' has no rate on {on_date.isoformat()}"
            raise ValidationError(msg, code=error_codes.TAX_LEVEL_HAS_NO_RATE)

        return rate.percentage
