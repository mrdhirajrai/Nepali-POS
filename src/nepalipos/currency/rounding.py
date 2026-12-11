"""Decimal-safe numeric parsing and rounding helpers for monetary amounts."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import TypeAlias

from nepalipos.exceptions import InvalidAmountError

MoneyInput: TypeAlias = Decimal | int | str


def to_decimal(value: MoneyInput, *, field_name: str = "amount") -> Decimal:
    """Convert ``Decimal``, ``int``, or decimal ``str`` to a finite ``Decimal``.

    Binary ``float`` and ``bool`` values are rejected to avoid silent
    floating-point representation errors in financial arithmetic.
    """
    if isinstance(value, bool):
        raise TypeError(f"{field_name} cannot be a bool; pass Decimal, int, or decimal str.")
    if isinstance(value, float):
        raise TypeError(
            f"{field_name} cannot be a binary float; pass Decimal, int, or decimal str."
        )

    if isinstance(value, Decimal):
        result = value
    elif isinstance(value, int):
        result = Decimal(value)
    elif isinstance(value, str):
        cleaned = value.strip()
        if not cleaned:
            raise InvalidAmountError(f"{field_name} cannot be an empty string.")
        try:
            result = Decimal(cleaned)
        except InvalidOperation as exc:
            raise InvalidAmountError(f"Invalid {field_name}: {value!r}") from exc
    else:
        raise TypeError(f"{field_name} must be Decimal, int, or str, got {type(value).__name__}.")

    if not result.is_finite():
        raise InvalidAmountError(f"{field_name} must be a finite number, got {value!r}.")
    return result


def round_npr(
    value: MoneyInput,
    *,
    places: int = 2,
    rounding: str = ROUND_HALF_UP,
    field_name: str = "amount",
) -> Decimal:
    """Quantize a monetary value to ``places`` decimal places.

    Normalizes ``-0.00`` to positive zero.
    """
    if isinstance(places, bool) or not isinstance(places, int) or places < 0:
        raise ValueError("places must be a non-negative integer.")

    amount = to_decimal(value, field_name=field_name)
    quantum = Decimal("1") if places == 0 else Decimal(f"1e-{places}")
    rounded = amount.quantize(quantum, rounding=rounding)
    if rounded == 0:
        return Decimal("0").quantize(quantum)
    return rounded
