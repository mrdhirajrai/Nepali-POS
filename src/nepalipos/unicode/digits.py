"""Conversion between ASCII digits and Nepali (Devanagari) digits."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from decimal import Decimal

_ASCII_TO_NEPALI_TABLE = str.maketrans("0123456789", "०१२३४५६७८९")
_NEPALI_TO_ASCII_TABLE = str.maketrans("०१२३४५६७८९", "0123456789")


def to_nepali_digits(value: str | int | Decimal) -> str:
    """Convert ASCII digits (0-9) in ``value`` to Nepali Devanagari digits (०-९).

    Non-digit characters (decimal points, commas, dashes, letters, spaces)
    are preserved as-is.
    """
    if isinstance(value, bool):
        raise TypeError("Boolean values are not supported; pass str, int, or Decimal.")
    return str(value).translate(_ASCII_TO_NEPALI_TABLE)


def to_ascii_digits(value: str) -> str:
    """Convert Nepali Devanagari digits (०-९) in ``value`` to ASCII digits (0-9).

    Non-digit characters are preserved as-is.
    """
    if not isinstance(value, str):
        raise TypeError("value must be a str.")
    return value.translate(_NEPALI_TO_ASCII_TABLE)
