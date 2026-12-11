"""Decimal-safe discount calculation helpers."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum
from typing import Literal

from nepalipos.currency.rounding import MoneyInput, round_npr, to_decimal
from nepalipos.exceptions import InvalidAmountError


class DiscountType(StrEnum):
    """Supported discount calculation strategies."""

    PERCENTAGE = "percentage"
    FIXED = "fixed"


@dataclass(frozen=True, slots=True)
class DiscountResult:
    """Structured result of applying a discount to an amount."""

    original_amount: Decimal
    discount_amount: Decimal
    net_amount: Decimal
    discount_type: DiscountType
    discount_value: Decimal


def apply_discount(
    amount: MoneyInput,
    discount: MoneyInput,
    *,
    discount_type: DiscountType | Literal["percentage", "fixed"] = DiscountType.PERCENTAGE,
    decimals: int = 2,
    rounding: str = ROUND_HALF_UP,
) -> DiscountResult:
    """Apply a percentage or fixed discount to a non-negative monetary amount."""
    resolved_type = DiscountType(discount_type)
    original = round_npr(amount, places=decimals, rounding=rounding, field_name="amount")
    if original < 0:
        raise InvalidAmountError("amount cannot be negative.")

    discount_val = to_decimal(discount, field_name="discount")
    if discount_val < 0:
        raise InvalidAmountError("discount cannot be negative.")

    if resolved_type is DiscountType.PERCENTAGE:
        if discount_val > Decimal("100"):
            raise InvalidAmountError("Percentage discount cannot exceed 100.")
        discount_amount = round_npr(
            original * (discount_val / Decimal("100")),
            places=decimals,
            rounding=rounding,
            field_name="discount_amount",
        )
    else:
        discount_amount = round_npr(
            discount_val,
            places=decimals,
            rounding=rounding,
            field_name="discount_amount",
        )
        if discount_amount > original:
            raise InvalidAmountError("Fixed discount cannot exceed the original amount.")

    net_amount = round_npr(
        original - discount_amount,
        places=decimals,
        rounding=rounding,
        field_name="net_amount",
    )

    return DiscountResult(
        original_amount=original,
        discount_amount=discount_amount,
        net_amount=net_amount,
        discount_type=resolved_type,
        discount_value=discount_val,
    )
