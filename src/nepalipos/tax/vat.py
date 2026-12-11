"""Configurable Value Added Tax (VAT) calculations."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum
from typing import Literal

from nepalipos.currency.rounding import MoneyInput, round_npr, to_decimal
from nepalipos.exceptions import InvalidAmountError, InvalidTaxRateError

DEFAULT_NEPAL_VAT_RATE = Decimal("13")


class TaxMode(StrEnum):
    """Whether tax is added on top of or extracted from the given amount."""

    EXCLUSIVE = "exclusive"
    INCLUSIVE = "inclusive"


@dataclass(frozen=True, slots=True)
class VatResult:
    """Structured result from a VAT calculation."""

    base_amount: Decimal
    vat_amount: Decimal
    total: Decimal
    rate: Decimal
    mode: TaxMode
    rounding: str
    decimals: int


def _resolve_tax_mode(
    mode: TaxMode | Literal["exclusive", "inclusive"] | None,
    inclusive: bool | None,
) -> TaxMode:
    resolved_mode = TaxMode(mode) if mode is not None else None
    if resolved_mode is not None and inclusive is not None:
        if (resolved_mode is TaxMode.INCLUSIVE) != inclusive:
            raise ValueError("Conflicting 'mode' and 'inclusive' arguments provided.")
        return resolved_mode
    if resolved_mode is not None:
        return resolved_mode
    if inclusive is not None:
        return TaxMode.INCLUSIVE if inclusive else TaxMode.EXCLUSIVE
    return TaxMode.EXCLUSIVE


def calculate_vat(
    amount: MoneyInput,
    *,
    rate: MoneyInput = DEFAULT_NEPAL_VAT_RATE,
    mode: TaxMode | Literal["exclusive", "inclusive"] | None = None,
    inclusive: bool | None = None,
    decimals: int = 2,
    rounding: str = ROUND_HALF_UP,
) -> VatResult:
    """Calculate VAT in exclusive or inclusive mode using ``Decimal`` arithmetic.

    Args:
        amount: Non-negative monetary amount (base amount in exclusive mode,
            tax-inclusive total in inclusive mode). Binary ``float`` is rejected.
        rate: VAT percentage (for example ``"13"`` for 13%). Must be ``>= 0``.
        mode: Explicit ``TaxMode.EXCLUSIVE`` or ``TaxMode.INCLUSIVE``.
        inclusive: Optional boolean alternative to ``mode`` (False = exclusive,
            True = inclusive). Prefer ``mode`` for clarity.
        decimals: Number of decimal places to round monetary outputs to.
        rounding: ``decimal`` rounding mode constant (default ``ROUND_HALF_UP``).

    Returns:
        ``VatResult`` with ``base_amount``, ``vat_amount``, ``total``, ``rate``,
        ``mode``, ``rounding``, and ``decimals``.
    """
    resolved_mode = _resolve_tax_mode(mode, inclusive)
    raw_amount = to_decimal(amount, field_name="amount")
    if raw_amount < 0:
        raise InvalidAmountError("amount for VAT calculation cannot be negative.")

    parsed_rate = to_decimal(rate, field_name="rate")
    if parsed_rate < 0:
        raise InvalidTaxRateError("VAT rate cannot be negative.")

    rate_fraction = parsed_rate / Decimal("100")

    if resolved_mode is TaxMode.EXCLUSIVE:
        base_amount = round_npr(raw_amount, places=decimals, rounding=rounding, field_name="amount")
        vat_amount = round_npr(
            base_amount * rate_fraction,
            places=decimals,
            rounding=rounding,
            field_name="vat_amount",
        )
        total = round_npr(
            base_amount + vat_amount,
            places=decimals,
            rounding=rounding,
            field_name="total",
        )
    else:
        total = round_npr(raw_amount, places=decimals, rounding=rounding, field_name="amount")
        divisor = Decimal("1") + rate_fraction
        base_amount = round_npr(
            total / divisor,
            places=decimals,
            rounding=rounding,
            field_name="base_amount",
        )
        vat_amount = round_npr(
            total - base_amount,
            places=decimals,
            rounding=rounding,
            field_name="vat_amount",
        )

    return VatResult(
        base_amount=base_amount,
        vat_amount=vat_amount,
        total=total,
        rate=parsed_rate,
        mode=resolved_mode,
        rounding=rounding,
        decimals=decimals,
    )
