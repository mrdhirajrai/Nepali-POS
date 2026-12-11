"""Tax profiles and composite tax calculation helpers."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import TYPE_CHECKING, Literal

from nepalipos.exceptions import InvalidTaxRateError
from nepalipos.tax.vat import DEFAULT_NEPAL_VAT_RATE, TaxMode, VatResult, calculate_vat

if TYPE_CHECKING:
    from nepalipos.currency.rounding import MoneyInput


@dataclass(frozen=True, slots=True)
class TaxProfile:
    """Declarative tax configuration with provenance metadata.

    Separates legal tax rate configuration from the calculation engine so
    applications can swap or override rates explicitly.
    """

    name: str
    rate: Decimal
    effective_from: date | None = None
    source: str = ""

    def __post_init__(self) -> None:
        if self.rate < 0:
            raise InvalidTaxRateError("TaxProfile.rate cannot be negative.")


NEPAL_STANDARD_VAT_PROFILE = TaxProfile(
    name="Nepal Standard VAT",
    rate=DEFAULT_NEPAL_VAT_RATE,
    effective_from=date(2005, 1, 15),
    source="Value Added Tax Act, 2052 (1996) — verify current Inland Revenue Department rates",
)

NEPAL_ZERO_VAT_PROFILE = TaxProfile(
    name="Nepal Zero-Rated VAT",
    rate=Decimal("0"),
    effective_from=date(2005, 1, 15),
    source="Value Added Tax Act, 2052 (1996) — zero-rated supplies",
)


def calculate_with_profile(
    amount: MoneyInput,
    profile: TaxProfile = NEPAL_STANDARD_VAT_PROFILE,
    *,
    mode: TaxMode | Literal["exclusive", "inclusive"] = TaxMode.EXCLUSIVE,
    decimals: int = 2,
    rounding: str = ROUND_HALF_UP,
) -> VatResult:
    """Calculate VAT using a declarative ``TaxProfile``."""
    return calculate_vat(
        amount=amount,
        rate=profile.rate,
        mode=mode,
        decimals=decimals,
        rounding=rounding,
    )
