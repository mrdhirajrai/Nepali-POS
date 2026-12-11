from __future__ import annotations

from decimal import Decimal

import pytest

from nepalipos.exceptions import InvalidInvoiceError
from nepalipos.pos import InvoiceLineInput, calculate_invoice
from nepalipos.tax import DiscountType, TaxMode


class TestInvoiceCalculator:
    def test_empty_cart(self) -> None:
        inv = calculate_invoice([])
        assert inv.lines == ()
        assert inv.gross_subtotal == Decimal("0.00")
        assert inv.line_discount_total == Decimal("0.00")
        assert inv.invoice_discount_total == Decimal("0.00")
        assert inv.taxable_subtotal == Decimal("0.00")
        assert inv.vat_total == Decimal("0.00")
        assert inv.grand_total == Decimal("0.00")

    def test_multi_line_exclusive_invoice(self) -> None:
        inv = calculate_invoice(
            [
                InvoiceLineInput(description="Masala Tea", quantity=2, unit_price="120.00"),
                InvoiceLineInput(description="Momo Plate", quantity=1, unit_price="250.00"),
            ],
            vat_rate="13",
            tax_mode=TaxMode.EXCLUSIVE,
        )
        assert inv.gross_subtotal == Decimal("490.00")
        assert inv.taxable_subtotal == Decimal("490.00")
        assert inv.vat_total == Decimal("63.70")
        assert inv.grand_total == Decimal("553.70")
        assert inv.taxable_subtotal + inv.vat_total == inv.grand_total

    def test_line_discounts_tax_exempt_and_custom_vat_rate(self) -> None:
        inv = calculate_invoice(
            [
                InvoiceLineInput(
                    description="Notebook",
                    quantity=2,
                    unit_price="100.00",
                    discount_rate="10",
                ),
                InvoiceLineInput(
                    description="Fresh Milk",
                    quantity=1,
                    unit_price="100.00",
                    tax_exempt=True,
                ),
                InvoiceLineInput(
                    description="Special Item",
                    quantity=1,
                    unit_price="100.00",
                    discount_amount="20.00",
                    vat_rate="5",
                ),
            ]
        )
        # Line 1: 200 - 20 = 180 + 23.40 VAT = 203.40
        # Line 2: 100 + 0 VAT = 100.00
        # Line 3: 100 - 20 = 80 + 4.00 VAT = 84.00
        assert inv.gross_subtotal == Decimal("400.00")
        assert inv.line_discount_total == Decimal("40.00")
        assert inv.taxable_subtotal == Decimal("360.00")
        assert inv.vat_total == Decimal("27.40")
        assert inv.grand_total == Decimal("387.40")

    def test_proportional_invoice_level_discount(self) -> None:
        inv = calculate_invoice(
            [
                InvoiceLineInput(description="A", quantity=1, unit_price="100.00"),
                InvoiceLineInput(description="B", quantity=1, unit_price="200.00"),
            ],
            invoice_discount="10.00",
            invoice_discount_type=DiscountType.FIXED,
        )
        assert inv.invoice_discount_total == Decimal("10.00")
        assert inv.taxable_subtotal == Decimal("290.00")
        assert inv.taxable_subtotal + inv.vat_total == inv.grand_total

    def test_inclusive_mode_invoice(self) -> None:
        inv = calculate_invoice(
            [InvoiceLineInput(description="Coffee", quantity=1, unit_price="113.00")],
            vat_rate="13",
            tax_mode=TaxMode.INCLUSIVE,
        )
        assert inv.taxable_subtotal == Decimal("100.00")
        assert inv.vat_total == Decimal("13.00")
        assert inv.grand_total == Decimal("113.00")

    def test_invoice_validation_errors(self) -> None:
        with pytest.raises(InvalidInvoiceError):
            calculate_invoice([], vat_rate="-1")
        with pytest.raises(InvalidInvoiceError):
            calculate_invoice([InvoiceLineInput(description="Bad", quantity=-1, unit_price="10")])
        with pytest.raises(InvalidInvoiceError):
            calculate_invoice([InvoiceLineInput(description="Bad", quantity=1, unit_price="-10")])
        with pytest.raises(InvalidInvoiceError):
            calculate_invoice(
                [
                    InvoiceLineInput(
                        description="Both",
                        quantity=1,
                        unit_price="100",
                        discount_rate="5",
                        discount_amount="5",
                    )
                ]
            )
        with pytest.raises(InvalidInvoiceError):
            calculate_invoice(
                [
                    InvoiceLineInput(
                        description="Over", quantity=1, unit_price="100", discount_amount="150"
                    )
                ]
            )
        with pytest.raises(InvalidInvoiceError):
            calculate_invoice(
                [
                    InvoiceLineInput(
                        description="BadTax", quantity=1, unit_price="100", vat_rate="-5"
                    )
                ]
            )
        with pytest.raises(InvalidInvoiceError):
            calculate_invoice(
                [],
                invoice_discount="10.00",
                invoice_discount_type=DiscountType.FIXED,
            )
