from __future__ import annotations

from decimal import Decimal

import pytest

from nepalipos.unicode import normalize_devanagari, to_ascii_digits, to_nepali_digits


class TestDigitConversion:
    def test_to_nepali_digits(self) -> None:
        assert to_nepali_digits("9841234567") == "९८४१२३४५६७"
        assert to_nepali_digits(2083) == "२०८३"
        assert to_nepali_digits(Decimal("1,250.50".replace(",", ""))) == "१२५०.५०"
        assert to_nepali_digits("Rs. 1,250.00 / ९८") == "Rs. १,२५०.०० / ९८"
        assert to_nepali_digits("") == ""

    def test_to_ascii_digits(self) -> None:
        assert to_ascii_digits("९८४१२३४५६७") == "9841234567"
        assert to_ascii_digits("रु. १,२५०.५० (2026)") == "रु. 1,250.50 (2026)"
        assert to_ascii_digits("") == ""

    def test_digit_conversion_type_errors(self) -> None:
        with pytest.raises(TypeError):
            to_nepali_digits(True)
        with pytest.raises(TypeError):
            to_ascii_digits(123)  # type: ignore[arg-type]


class TestDevanagariNormalization:
    def test_normalize_devanagari_nfc_and_whitespace(self) -> None:
        # Decomposed Devanagari ka + nukta vs composed if applicable, and whitespace collapsing
        text = "  काठमाडौँ   नेपाल\n\t२०८३  "
        assert normalize_devanagari(text) == text
        assert normalize_devanagari(text, collapse_whitespace=True) == "काठमाडौँ नेपाल २०८३"
        assert normalize_devanagari("१२३", form="NFKC") == "१२३"

    def test_normalize_devanagari_invalid_form(self) -> None:
        with pytest.raises(ValueError):
            normalize_devanagari("नेपाल", form="NFD")  # type: ignore[arg-type]
