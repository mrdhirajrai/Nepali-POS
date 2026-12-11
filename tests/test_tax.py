from __future__ import annotations

from decimal import ROUND_DOWN, Decimal

import pytest

from nepalipos.exceptions import InvalidAmountError, InvalidTaxRateError
from nepalipos.tax import (
    NEPAL_STANDARD_VAT_PROFILE,
    NEPAL_ZERO_VAT_PROFILE,
    DiscountType,
    TaxMode,
    TaxProfile,
    apply_discount,
    calculate_vat,
    calculate_with_profile,
)


class TestVatCalculation:
    def test_exclusive_standard_vat(self) -> None:
        result = calculate_vat(amount="1000.00", rate="13", inclusive=False)
        assert result.base_amount == Decimal("1000.00")
        assert result.vat_amount == Decimal("130.00")
        assert result.total == Decimal("1130.00")
        assert result.rate == Decimal("13")
        assert result.mode is TaxMode.EXCLUSIVE

    def test_inclusive_standard_vat_exact_and_rounding_invariant(self) -> None:
        exact = calculate_vat(amount="1130.00", rate="13", mode=TaxMode.INCLUSIVE)
        assert exact.base_amount == Decimal("1000.00")
        assert exact.vat_amount == Decimal("130.00")
        assert exact.total == Decimal("1130.00")

        # Non-exact amount must preserve base_amount + vat_amount == total
        rounded = calculate_vat(amount="100.00", rate="13", mode=TaxMode.INCLUSIVE)
        assert rounded.base_amount == Decimal("88.50")
        assert rounded.vat_amount == Decimal("11.50")
        assert rounded.base_amount + rounded.vat_amount == rounded.total

    def test_zero_rate_and_custom_rounding(self) -> None:
        zero_res = calculate_vat("500.00", rate="0")
        assert zero_res.vat_amount == Decimal("0.00")
        assert zero_res.total == Decimal("500.00")

        down_res = calculate_vat("10.05", rate="13", rounding=ROUND_DOWN)
        assert down_res.vat_amount == Decimal("1.30")
        assert down_res.total == Decimal("11.35")

    def test_vat_mode_defaults_and_conflicts(self) -> None:
        default_res = calculate_vat("100")
        assert default_res.mode is TaxMode.EXCLUSIVE
        assert default_res.total == Decimal("113.00")

        matching_res = calculate_vat("113.00", mode=TaxMode.INCLUSIVE, inclusive=True)
        assert matching_res.base_amount == Decimal("100.00")

        with pytest.raises(ValueError):
            calculate_vat("100.00", mode=TaxMode.EXCLUSIVE, inclusive=True)

    def test_vat_invalid_inputs(self) -> None:
        with pytest.raises(InvalidAmountError):
            calculate_vat("-10.00")
        with pytest.raises(InvalidTaxRateError):
            calculate_vat("100.00", rate="-5")
        with pytest.raises(TypeError):
            calculate_vat(100.0)  # type: ignore[arg-type]


class TestDiscountsAndProfiles:
    def test_apply_percentage_and_fixed_discount(self) -> None:
        pct = apply_discount("1000.00", "15", discount_type=DiscountType.PERCENTAGE)
        assert pct.discount_amount == Decimal("150.00")
        assert pct.net_amount == Decimal("850.00")

        fixed = apply_discount("1000.00", "250.00", discount_type=DiscountType.FIXED)
        assert fixed.discount_amount == Decimal("250.00")
        assert fixed.net_amount == Decimal("750.00")

    def test_apply_discount_errors(self) -> None:
        with pytest.raises(InvalidAmountError):
            apply_discount("-10", "5")
        with pytest.raises(InvalidAmountError):
            apply_discount("100", "-5")
        with pytest.raises(InvalidAmountError):
            apply_discount("100", "105", discount_type=DiscountType.PERCENTAGE)
        with pytest.raises(InvalidAmountError):
            apply_discount("100", "150", discount_type=DiscountType.FIXED)

    def test_tax_profiles(self) -> None:
        std = calculate_with_profile("1000.00", NEPAL_STANDARD_VAT_PROFILE)
        assert std.vat_amount == Decimal("130.00")

        zero = calculate_with_profile("1000.00", NEPAL_ZERO_VAT_PROFILE)
        assert zero.vat_amount == Decimal("0.00")

        with pytest.raises(InvalidTaxRateError):
            TaxProfile(name="Bad", rate=Decimal("-1"))
