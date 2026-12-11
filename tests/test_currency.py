from __future__ import annotations

from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal

import pytest

from nepalipos.currency import (
    format_npr,
    npr_to_words,
    number_to_words,
    parse_npr,
    round_npr,
    to_decimal,
)
from nepalipos.exceptions import InvalidAmountError


class TestRoundingAndDecimal:
    def test_to_decimal_accepts_int_str_decimal(self) -> None:
        assert to_decimal(100) == Decimal("100")
        assert to_decimal(" 123.45 ") == Decimal("123.45")
        assert to_decimal(Decimal("99.90")) == Decimal("99.90")

    @pytest.mark.parametrize("bad_value", [12.34, True, False, object()])
    def test_to_decimal_rejects_float_bool_and_unknown_types(self, bad_value: object) -> None:
        with pytest.raises(TypeError):
            to_decimal(bad_value)  # type: ignore[arg-type]

    @pytest.mark.parametrize("bad_str", ["", "   ", "abc", "NaN", "Infinity", "-Infinity"])
    def test_to_decimal_rejects_invalid_and_non_finite_strings(self, bad_str: str) -> None:
        with pytest.raises(InvalidAmountError):
            to_decimal(bad_str)

    def test_round_npr_commercial_half_up_and_zero_normalization(self) -> None:
        assert round_npr("10.005") == Decimal("10.01")
        assert round_npr("10.004") == Decimal("10.00")
        assert round_npr("10.005", rounding=ROUND_DOWN) == Decimal("10.00")
        assert round_npr("-0.001") == Decimal("0.00")
        assert str(round_npr("-0.001")) == "0.00"
        assert round_npr("123.6", places=0) == Decimal("124")

    def test_round_npr_rejects_invalid_places(self) -> None:
        with pytest.raises(ValueError):
            round_npr("10.00", places=-1)
        with pytest.raises(ValueError):
            round_npr("10.00", places=True)


class TestFormatAndParseNpr:
    @pytest.mark.parametrize(
        ("amount", "expected"),
        [
            (0, "Rs. 0.00"),
            (5, "Rs. 5.00"),
            (999, "Rs. 999.00"),
            (1000, "Rs. 1,000.00"),
            (125000, "Rs. 1,25,000.00"),
            ("12345678.9", "Rs. 1,23,45,678.90"),
            ("1000000000", "Rs. 1,00,00,00,000.00"),
            ("-125000.5", "-Rs. 1,25,000.50"),
            ("-0.001", "Rs. 0.00"),
        ],
    )
    def test_format_npr_grouping_and_signs(self, amount: int | str, expected: str) -> None:
        assert format_npr(amount) == expected

    def test_format_npr_options(self) -> None:
        assert format_npr(125000, include_symbol=False) == "1,25,000.00"
        assert format_npr(125000, symbol="NPR") == "NPR 1,25,000.00"
        assert format_npr(125000, decimals=0) == "Rs. 1,25,000"
        assert format_npr(125000, nepali_digits=True) == "Rs. १,२५,०००.००"
        assert format_npr("10.005", rounding=ROUND_HALF_UP) == "Rs. 10.01"

    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("Rs. 1,25,000.00", Decimal("125000.00")),
            ("NPR 1,000.50", Decimal("1000.50")),
            ("रु. १,२५,०००.००", Decimal("125000.00")),
            ("-Rs. 500.25", Decimal("-500.25")),
            ("Rs. -500.25", Decimal("-500.25")),
            ("42", Decimal("42")),
        ],
    )
    def test_parse_npr_valid(self, raw: str, expected: Decimal) -> None:
        assert parse_npr(raw) == expected

    @pytest.mark.parametrize("bad_input", ["", "   ", "Rs.", "Rs. --10", "Rs. abc"])
    def test_parse_npr_invalid(self, bad_input: str) -> None:
        with pytest.raises(InvalidAmountError):
            parse_npr(bad_input)

    def test_parse_npr_rejects_non_string(self) -> None:
        with pytest.raises(TypeError):
            parse_npr(100)  # type: ignore[arg-type]


class TestNumberToWords:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            (0, "Zero"),
            (1, "One"),
            (19, "Nineteen"),
            (25, "Twenty-Five"),
            (100, "One Hundred"),
            (125000, "One Lakh Twenty-Five Thousand"),
            (10500000, "One Crore Five Lakh"),
            (-42, "Minus Forty-Two"),
            ("100000000000", "One Kharab"),
        ],
    )
    def test_number_to_words_en(self, value: int | str, expected: str) -> None:
        assert number_to_words(value, language="en") == expected

    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            (0, "शून्य"),
            (25, "पच्चीस"),
            (29, "उनान्तीस"),
            (99, "उनान्सय"),
            (125000, "एक लाख पच्चीस हजार"),
            (10500000, "एक करोड पाँच लाख"),
            (-5, "ऋण पाँच"),
        ],
    )
    def test_number_to_words_ne(self, value: int | str, expected: str) -> None:
        assert number_to_words(value, language="ne") == expected

    def test_number_to_words_validation_errors(self) -> None:
        with pytest.raises(InvalidAmountError):
            number_to_words("12.50")
        with pytest.raises(InvalidAmountError):
            number_to_words(10**13)
        with pytest.raises(ValueError):
            number_to_words(10, language="fr")  # type: ignore[arg-type]

    @pytest.mark.parametrize(
        ("amount", "language", "expected"),
        [
            (0, "en", "Zero Rupees Only"),
            (1, "en", "One Rupee Only"),
            ("0.50", "en", "Fifty Paisa Only"),
            (125000, "en", "One Lakh Twenty-Five Thousand Rupees Only"),
            ("125000.50", "en", "One Lakh Twenty-Five Thousand Rupees and Fifty Paisa Only"),
            ("-10.25", "en", "Minus Ten Rupees and Twenty-Five Paisa Only"),
            (0, "ne", "शून्य रुपैयाँ मात्र"),
            ("0.75", "ne", "पचहत्तर पैसा मात्र"),
            (125000, "ne", "एक लाख पच्चीस हजार रुपैयाँ मात्र"),
            ("125000.50", "ne", "एक लाख पच्चीस हजार रुपैयाँ र पचास पैसा मात्र"),
            ("-50", "ne", "ऋण पचास रुपैयाँ मात्र"),
        ],
    )
    def test_npr_to_words(self, amount: int | str, language: str, expected: str) -> None:
        assert npr_to_words(amount, language=language) == expected  # type: ignore[arg-type]

    def test_npr_to_words_without_only_and_overflow(self) -> None:
        assert npr_to_words(100, include_only=False) == "One Hundred Rupees"
        assert npr_to_words(100, language="ne", include_only=False) == "एक सय रुपैयाँ"
        with pytest.raises(InvalidAmountError):
            npr_to_words(10**13)
