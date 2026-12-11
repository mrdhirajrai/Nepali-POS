"""NPR currency formatting and parsing utilities."""

from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal

from nepalipos.currency.rounding import MoneyInput, round_npr, to_decimal
from nepalipos.exceptions import InvalidAmountError
from nepalipos.unicode.digits import to_ascii_digits, to_nepali_digits

_PARSE_PREFIX_RE = re.compile(r"^(?:rs\.?|npr|रु\.?)\s*", re.IGNORECASE)


def _group_nepali_integer(integer_digits: str) -> str:
    """Apply South Asian / Nepali digit grouping (3 digits then groups of 2)."""
    if len(integer_digits) <= 3:
        return integer_digits
    last_three = integer_digits[-3:]
    prefix = integer_digits[:-3]
    groups: list[str] = []
    while len(prefix) > 2:
        groups.append(prefix[-2:])
        prefix = prefix[:-2]
    if prefix:
        groups.append(prefix)
    groups.reverse()
    return f"{','.join(groups)},{last_three}"


def format_npr(
    amount: MoneyInput,
    *,
    symbol: str = "Rs.",
    include_symbol: bool = True,
    decimals: int = 2,
    nepali_digits: bool = False,
    rounding: str = ROUND_HALF_UP,
) -> str:
    """Format an amount in Nepalese Rupees using Nepali digit grouping.

    Examples:
        >>> format_npr(125000)
        'Rs. 1,25,000.00'
        >>> format_npr("-125000.5", symbol="NPR")
        '-NPR 1,25,000.50'
        >>> format_npr(125000, nepali_digits=True)
        'Rs. १,२५,०००.००'
    """
    quantized = round_npr(amount, places=decimals, rounding=rounding)
    is_negative = quantized < 0
    absolute = abs(quantized)

    formatted_num = f"{absolute:f}"
    if "." in formatted_num:
        int_part, frac_part = formatted_num.split(".", 1)
        grouped = f"{_group_nepali_integer(int_part)}.{frac_part}"
    else:
        grouped = _group_nepali_integer(formatted_num)

    if nepali_digits:
        grouped = to_nepali_digits(grouped)

    sign = "-" if is_negative else ""
    if include_symbol and symbol:
        return f"{sign}{symbol} {grouped}"
    return f"{sign}{grouped}"


def parse_npr(text: str) -> Decimal:
    """Parse an invoice/display NPR string into a ``Decimal``.

    Supports optional currency prefixes (``Rs.``, ``Rs``, ``NPR``, ``रु``, ``रु.``),
    comma separators, leading sign before or after the symbol, and Nepali digits.
    """
    if not isinstance(text, str):
        raise TypeError(f"text must be a str, got {type(text).__name__}.")

    cleaned = to_ascii_digits(text).strip()
    if not cleaned:
        raise InvalidAmountError("Currency string cannot be empty.")

    sign = ""
    if cleaned[0] in ("+", "-"):
        sign = cleaned[0]
        cleaned = cleaned[1:].strip()

    cleaned = _PARSE_PREFIX_RE.sub("", cleaned).strip()

    if not sign and cleaned and cleaned[0] in ("+", "-"):
        sign = cleaned[0]
        cleaned = cleaned[1:].strip()

    if not cleaned:
        raise InvalidAmountError(f"Invalid currency string: {text!r}")

    normalized_number = cleaned.replace(",", "")
    if normalized_number.startswith(("+", "-")):
        raise InvalidAmountError(f"Invalid currency string: {text!r}")

    return to_decimal(f"{sign}{normalized_number}", field_name="amount")
