from __future__ import annotations

import pytest

from nepalipos.exceptions import InvalidPhoneNumberError
from nepalipos.validation import (
    is_valid_nepali_mobile,
    normalize_nepali_mobile,
    validate_nepali_mobile,
)


class TestNepaliMobileValidation:
    @pytest.mark.parametrize(
        ("raw", "expected_national", "expected_carrier"),
        [
            ("9841234567", "9841234567", "Nepal Telecom (NTC)"),
            ("9801234567", "9801234567", "Ncell"),
            ("9611234567", "9611234567", "Smart Telecom"),
            ("+977 984-123-4567", "9841234567", "Nepal Telecom (NTC)"),
            ("9779851234567", "9851234567", "Nepal Telecom (NTC)"),
            ("00977 (981) 1234567", "9811234567", "Ncell"),
            ("९८४१२३४५६७", "9841234567", "Nepal Telecom (NTC)"),
            ("9891234567", "9891234567", None),
        ],
    )
    def test_valid_mobile_numbers(
        self,
        raw: str,
        expected_national: str,
        expected_carrier: str | None,
    ) -> None:
        res = validate_nepali_mobile(raw)
        assert res.is_valid is True
        assert res.normalized == expected_national
        assert res.e164 == f"+977{expected_national}"
        assert res.carrier_hint == expected_carrier
        assert res.reason is None
        assert is_valid_nepali_mobile(raw) is True
        assert normalize_nepali_mobile(raw) == expected_national
        assert normalize_nepali_mobile(raw, output_format="e164") == f"+977{expected_national}"

    @pytest.mark.parametrize(
        "bad_number",
        [
            "",
            "   ",
            "984123456",
            "98412345678",
            "014221234",
            "9541234567",
            "+91 9841234567",
            "984-123-abcd",
            "984+1234567",
            "+977984123456a",
        ],
    )
    def test_invalid_mobile_numbers(self, bad_number: str) -> None:
        res = validate_nepali_mobile(bad_number)
        assert res.is_valid is False
        assert res.normalized is None
        assert res.e164 is None
        assert res.reason is not None
        assert is_valid_nepali_mobile(bad_number) is False
        with pytest.raises(InvalidPhoneNumberError):
            normalize_nepali_mobile(bad_number)

    def test_country_code_and_nepali_digit_flags(self) -> None:
        assert is_valid_nepali_mobile("+9779841234567", allow_country_code=False) is False
        assert is_valid_nepali_mobile("९८४१२३४५६७", allow_nepali_digits=False) is False

    def test_type_and_format_errors(self) -> None:
        with pytest.raises(TypeError):
            validate_nepali_mobile(9841234567)  # type: ignore[arg-type]
        with pytest.raises(ValueError):
            normalize_nepali_mobile("9841234567", output_format="local")  # type: ignore[arg-type]
