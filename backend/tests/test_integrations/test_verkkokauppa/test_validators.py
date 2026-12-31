import pytest
from django.core.exceptions import ValidationError

from tilavarauspalvelu.validators import is_numeric, validate_accounting_project

from tests.helpers import exact


def test_is_numeric() -> None:
    is_numeric("")
    is_numeric("12356")
    is_numeric("00000")

    msg = "['Value must be numeric']"
    with pytest.raises(ValidationError, match=exact(msg)):
        is_numeric("A2356")

    with pytest.raises(ValidationError, match=exact(msg)):
        is_numeric("12A56")

    with pytest.raises(ValidationError, match=exact(msg)):
        is_numeric("12356⁰")


def test_validate_accounting_project() -> None:
    validate_accounting_project("1234567")
    validate_accounting_project("1234567890")
    validate_accounting_project("123456789012")
    validate_accounting_project("12345678901234")
    validate_accounting_project("1234567890123456")

    msg = "['Value must be string of one of the following lengths: 7, 10, 12, 14, 16']"
    with pytest.raises(ValidationError, match=exact(msg)):
        validate_accounting_project("123456")

    with pytest.raises(ValidationError, match=exact(msg)):
        validate_accounting_project("12345678")

    with pytest.raises(ValidationError, match=exact(msg)):
        validate_accounting_project("1234567890123")

    with pytest.raises(ValidationError, match=exact(msg)):
        validate_accounting_project("123456789012345")

    with pytest.raises(ValidationError, match=exact(msg)):
        validate_accounting_project("12345678901234567")
