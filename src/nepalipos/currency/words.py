"""Nepali numbering-system number-to-words conversion (English and Nepali)."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from nepalipos.currency.rounding import MoneyInput, round_npr, to_decimal
from nepalipos.exceptions import InvalidAmountError

WordLanguage = Literal["en", "ne"]

_EN_UNITS = (
    "Zero",
    "One",
    "Two",
    "Three",
    "Four",
    "Five",
    "Six",
    "Seven",
    "Eight",
    "Nine",
    "Ten",
    "Eleven",
    "Twelve",
    "Thirteen",
    "Fourteen",
    "Fifteen",
    "Sixteen",
    "Seventeen",
    "Eighteen",
    "Nineteen",
)

_EN_TENS = (
    "",
    "",
    "Twenty",
    "Thirty",
    "Forty",
    "Fifty",
    "Sixty",
    "Seventy",
    "Eighty",
    "Ninety",
)

_NE_0_TO_99 = (
    "शून्य",
    "एक",
    "दुई",
    "तीन",
    "चार",
    "पाँच",
    "छ",
    "सात",
    "आठ",
    "नौ",
    "दस",
    "एघार",
    "बाह्र",
    "तेह्र",
    "चौध",
    "पन्ध्र",
    "सोह्र",
    "सत्र",
    "अठार",
    "उन्नाइस",
    "बीस",
    "एक्काइस",
    "बाइस",
    "तेइस",
    "चौबीस",
    "पच्चीस",
    "छब्बीस",
    "सत्ताइस",
    "अठ्ठाइस",
    "उनान्तीस",
    "तीस",
    "एकतीस",
    "बत्तीस",
    "तेत्तीस",
    "चौँतीस",
    "पैंतीस",
    "छत्तीस",
    "सैंतीस",
    "अठतीस",
    "उनान्चालीस",
    "चालीस",
    "एकचालीस",
    "बयालीस",
    "त्रिचालीस",
    "चवालीस",
    "पैंतालीस",
    "छयालीस",
    "सतचालीस",
    "अठचालीस",
    "उनान्चास",
    "पचास",
    "एकाउन्न",
    "बाउन्न",
    "त्रिपन्न",
    "चौवन्न",
    "पचपन्न",
    "छपन्न",
    "सन्ताउन्न",
    "अन्ठाउन्न",
    "उनान्साठी",
    "साठी",
    "एकसट्ठी",
    "बयसट्ठी",
    "त्रिसट्ठी",
    "चौँसट्ठी",
    "पैंसट्ठी",
    "छयसट्ठी",
    "सत्सट्ठी",
    "अठसट्ठी",
    "उनान्सत्तरी",
    "सत्तरी",
    "एकहत्तर",
    "बहत्तर",
    "त्रिहत्तर",
    "चौहत्तर",
    "पचहत्तर",
    "छयहत्तर",
    "सतहत्तर",
    "अठहत्तर",
    "उनासी",
    "असी",
    "एकासी",
    "बयासी",
    "त्रियासी",
    "चौरासी",
    "पचासी",
    "छयासी",
    "सतासी",
    "अठासी",
    "उनान्नब्बे",
    "नब्बे",
    "एकानब्बे",
    "बयानब्बे",
    "त्रियानब्बे",
    "चौरानब्बे",
    "पन्चानब्बे",
    "छयानब्बे",
    "सन्तानब्बे",
    "अन्ठानब्बे",
    "उनान्सय",
)

_EN_SCALES: tuple[tuple[int, str], ...] = (
    (10**11, "Kharab"),
    (10**9, "Arab"),
    (10**7, "Crore"),
    (10**5, "Lakh"),
    (10**3, "Thousand"),
    (10**2, "Hundred"),
)

_NE_SCALES: tuple[tuple[int, str], ...] = (
    (10**11, "खर्ब"),
    (10**9, "अर्ब"),
    (10**7, "करोड"),
    (10**5, "लाख"),
    (10**3, "हजार"),
    (10**2, "सय"),
)

MAX_SUPPORTED_INTEGER = 10**13 - 1


def _two_digits_en(n: int) -> str:
    if n < 20:
        return _EN_UNITS[n]
    tens, ones = divmod(n, 10)
    if ones == 0:
        return _EN_TENS[tens]
    return f"{_EN_TENS[tens]}-{_EN_UNITS[ones]}"


def _integer_to_words_en(n: int) -> str:
    if n == 0:
        return "Zero"
    parts: list[str] = []
    remainder = n
    for divisor, name in _EN_SCALES:
        quotient, remainder = divmod(remainder, divisor)
        if quotient:
            unit_words = (
                _two_digits_en(quotient) if quotient < 100 else _integer_to_words_en(quotient)
            )
            parts.append(f"{unit_words} {name}")
    if remainder:
        parts.append(_two_digits_en(remainder))
    return " ".join(parts)


def _integer_to_words_ne(n: int) -> str:
    if n == 0:
        return _NE_0_TO_99[0]
    parts: list[str] = []
    remainder = n
    for divisor, name in _NE_SCALES:
        quotient, remainder = divmod(remainder, divisor)
        if quotient:
            unit_words = _NE_0_TO_99[quotient] if quotient < 100 else _integer_to_words_ne(quotient)
            parts.append(f"{unit_words} {name}")
    if remainder:
        parts.append(_NE_0_TO_99[remainder])
    return " ".join(parts)


def _validate_language(language: str) -> None:
    if language not in ("en", "ne"):
        raise ValueError(f"Unsupported language: {language!r}. Expected 'en' or 'ne'.")


def number_to_words(value: int | Decimal | str, *, language: WordLanguage = "en") -> str:
    """Convert an integer (up to 99 Kharab / ``10**13 - 1``) into words.

    Uses the Nepali/South Asian numbering scale (Hundred, Thousand, Lakh, Crore,
    Arab, Kharab). Passing a fractional non-integer raises ``InvalidAmountError``;
    use ``npr_to_words`` for currency amounts with paisa.
    """
    _validate_language(language)
    dec = to_decimal(value, field_name="value")
    if dec != dec.to_integral_value():
        raise InvalidAmountError(
            "number_to_words expects an integer value; use npr_to_words for amounts with decimals."
        )

    num = int(dec)
    is_negative = num < 0
    abs_num = abs(num)

    if abs_num > MAX_SUPPORTED_INTEGER:
        raise InvalidAmountError(
            f"Value {num} exceeds maximum supported magnitude ({MAX_SUPPORTED_INTEGER})."
        )

    words = _integer_to_words_en(abs_num) if language == "en" else _integer_to_words_ne(abs_num)
    if is_negative and abs_num > 0:
        prefix = "Minus " if language == "en" else "ऋण "
        return f"{prefix}{words}"
    return words


def npr_to_words(
    amount: MoneyInput,
    *,
    language: WordLanguage = "en",
    include_only: bool = True,
    rounding: str = ROUND_HALF_UP,
) -> str:
    """Convert an NPR currency amount into words (Rupees and Paisa).

    Amounts are quantized to 2 decimal places (paisa) using ``rounding``
    (``ROUND_HALF_UP`` by default).

    Examples:
        >>> npr_to_words(125000)
        'One Lakh Twenty-Five Thousand Rupees Only'
        >>> npr_to_words("125000.50", language="en")
        'One Lakh Twenty-Five Thousand Rupees and Fifty Paisa Only'
        >>> npr_to_words(125000, language="ne")
        'एक लाख पच्चीस हजार रुपैयाँ मात्र'
    """
    _validate_language(language)
    quantized = round_npr(amount, places=2, rounding=rounding)
    is_negative = quantized < 0
    abs_amount = abs(quantized)

    total_paisa = int((abs_amount * Decimal("100")).to_integral_exact())
    rupees, paisa = divmod(total_paisa, 100)

    if rupees > MAX_SUPPORTED_INTEGER:
        raise InvalidAmountError(
            f"Rupee amount {rupees} exceeds maximum supported magnitude ({MAX_SUPPORTED_INTEGER})."
        )

    if language == "en":
        rupee_unit = "Rupee" if rupees == 1 else "Rupees"
        if rupees == 0 and paisa == 0:
            phrase = "Zero Rupees"
        elif rupees == 0:
            phrase = f"{_integer_to_words_en(paisa)} Paisa"
        elif paisa == 0:
            phrase = f"{_integer_to_words_en(rupees)} {rupee_unit}"
        else:
            phrase = (
                f"{_integer_to_words_en(rupees)} {rupee_unit} "
                f"and {_integer_to_words_en(paisa)} Paisa"
            )
        if include_only:
            phrase = f"{phrase} Only"
        if is_negative:
            phrase = f"Minus {phrase}"
        return phrase

    # Nepali (Devanagari)
    if rupees == 0 and paisa == 0:
        phrase = "शून्य रुपैयाँ"
    elif rupees == 0:
        phrase = f"{_integer_to_words_ne(paisa)} पैसा"
    elif paisa == 0:
        phrase = f"{_integer_to_words_ne(rupees)} रुपैयाँ"
    else:
        phrase = f"{_integer_to_words_ne(rupees)} रुपैयाँ र {_integer_to_words_ne(paisa)} पैसा"

    if include_only:
        phrase = f"{phrase} मात्र"
    if is_negative:
        phrase = f"ऋण {phrase}"
    return phrase
