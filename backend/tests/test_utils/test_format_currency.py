from decimal import Decimal

import pytest

from tilavarauspalvelu.exceptions import InvalidPriceError
from tilavarauspalvelu.templatetags.tilavarauspalvelu import format_currency

from tests.helpers import exact

# ── Format currency ──


def test_format_currency() -> None:
    assert format_currency(Decimal("1234.5")) == "1 234,50"


def test_format_currency__not_a_number() -> None:
    msg = "Error trying to format value as currency. 'abc' is not a number."
    with pytest.raises(InvalidPriceError, match=exact(msg)):
        format_currency("abc")
