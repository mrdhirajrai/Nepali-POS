"""Taxation, VAT, and discount utilities."""

from nepalipos.tax.calculator import (
    NEPAL_STANDARD_VAT_PROFILE,
    NEPAL_ZERO_VAT_PROFILE,
    TaxProfile,
    calculate_with_profile,
)
from nepalipos.tax.discounts import DiscountResult, DiscountType, apply_discount
from nepalipos.tax.vat import DEFAULT_NEPAL_VAT_RATE, TaxMode, VatResult, calculate_vat

__all__ = [
    "DEFAULT_NEPAL_VAT_RATE",
    "NEPAL_STANDARD_VAT_PROFILE",
    "NEPAL_ZERO_VAT_PROFILE",
    "DiscountResult",
    "DiscountType",
    "TaxMode",
    "TaxProfile",
    "VatResult",
    "apply_discount",
    "calculate_vat",
    "calculate_with_profile",
]
