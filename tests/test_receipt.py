from __future__ import annotations

import pytest

from nepalipos.pos import (
    BillMetadata,
    EscPosOptions,
    InvoiceLineInput,
    ShopInfo,
    calculate_invoice,
    format_escpos_preview,
    increment_bill_number,
    render_escpos_receipt,
    render_html_invoice,
    render_text_receipt,
)
from nepalipos.pos.receipt import (
    ESC_BOLD_ON,
    ESC_CASH_DRAWER_KICK,
    ESC_INIT,
    GS_CUT_PARTIAL,
    GS_SIZE_DOUBLE_BOTH,
    GS_SIZE_DOUBLE_HEIGHT,
)
from nepalipos.tax import DiscountType, TaxMode


def _sample_invoice():
    return calculate_invoice(
        [
            InvoiceLineInput(
                description="Masala Tea & Snacks",
                quantity=2,
                unit_price="120.00",
                discount_rate="10",
            ),
            InvoiceLineInput(
                description="Fresh Milk",
                quantity=1,
                unit_price="100.00",
                tax_exempt=True,
            ),
        ],
        vat_rate="13",
        tax_mode=TaxMode.EXCLUSIVE,
        invoice_discount="10.00",
        invoice_discount_type=DiscountType.FIXED,
    )


class TestBillNumberIncrement:
    @pytest.mark.parametrize(
        ("current", "expected"),
        [
            ("", "INV-0001"),
            ("   ", "INV-0001"),
            ("INV-0001", "INV-0002"),
            ("INV-0009", "INV-0010"),
            ("99", "100"),
            ("BILL-A", "BILL-A-2"),
        ],
    )
    def test_increment_bill_number(self, current: str, expected: str) -> None:
        assert increment_bill_number(current) == expected


class TestPlainTextReceipt:
    def test_render_text_receipt_42_and_32_cols(self) -> None:
        calc = _sample_invoice()
        shop = ShopInfo(
            name="Himalayan Mart",
            address="Thamel, Kathmandu",
            phone="9841234567",
            pan_vat="301234567",
            footer_note="Visit again!",
        )
        bill = BillMetadata(
            bill_number="INV-0042",
            issued_at="2026-12-08 13:45",
            customer_name="Sita",
            cashier="Ram",
        )

        text_42 = render_text_receipt(calc, shop=shop, bill=bill, columns=42)
        assert "Himalayan Mart" in text_42
        assert "PAN/VAT: 301234567" in text_42
        assert "INV-0042" in text_42
        assert "Customer: Sita" in text_42
        assert "Cashier: Ram" in text_42
        assert "[Exempt]" in text_42
        assert "GRAND TOTAL" in text_42
        assert "In Words:" in text_42
        assert all(len(line) <= 42 for line in text_42.splitlines())

        text_32 = render_text_receipt(calc, shop=shop, bill=bill, columns=32, include_words=False)
        assert "In Words:" not in text_32
        assert all(len(line) <= 32 for line in text_32.splitlines())

    def test_render_text_receipt_empty_cart_and_width_validation(self) -> None:
        empty_calc = calculate_invoice([])
        text = render_text_receipt(empty_calc, bill=BillMetadata(issued_at="2026-12-08 13:45"))
        assert "(No items)" in text

        with pytest.raises(ValueError):
            render_text_receipt(empty_calc, columns=20)


class TestEscPosReceipt:
    def test_escpos_commands_and_flags(self) -> None:
        calc = _sample_invoice()
        shop = ShopInfo(name="Pokhara Cafe", phone="061-555555", pan_vat="600111222")
        bill = BillMetadata(bill_number="POS-010", issued_at="2026-12-08 13:50")

        payload = render_escpos_receipt(
            calc,
            shop=shop,
            bill=bill,
            options=EscPosOptions(
                columns=42,
                double_height_header=True,
                bold_total=True,
                cut_paper=True,
                open_cash_drawer=True,
            ),
        )
        assert payload.startswith(ESC_INIT)
        assert ESC_CASH_DRAWER_KICK in payload
        assert GS_SIZE_DOUBLE_BOTH in payload
        assert ESC_BOLD_ON in payload
        assert GS_SIZE_DOUBLE_HEIGHT in payload
        assert payload.endswith(GS_CUT_PARTIAL)
        assert b"Pokhara Cafe" in payload
        assert b"GRAND TOTAL" in payload

        preview = format_escpos_preview(payload)
        assert "[ESC @ INIT]" in preview
        assert "[ESC p OPEN CASH DRAWER]" in preview
        assert "[GS V PARTIAL CUT]" in preview

    def test_escpos_without_cut_drawer_or_double_size_and_safe_encoding(self) -> None:
        calc = calculate_invoice(
            [InvoiceLineInput(description="नेपाली चिया", quantity=1, unit_price="50.00")]
        )
        payload = render_escpos_receipt(
            calc,
            shop=ShopInfo(name="चिया पसल", address=""),
            bill=BillMetadata(issued_at="2026-12-08 14:00"),
            options=EscPosOptions(
                columns=32,
                double_height_header=False,
                bold_total=False,
                cut_paper=False,
                open_cash_drawer=False,
            ),
        )
        assert ESC_CASH_DRAWER_KICK not in payload
        assert GS_SIZE_DOUBLE_BOTH not in payload
        assert GS_CUT_PARTIAL not in payload

        with pytest.raises(ValueError):
            render_escpos_receipt(calc, options=EscPosOptions(columns=16))


class TestHtmlInvoice:
    def test_html_a4_and_80mm_and_escaping(self) -> None:
        calc = _sample_invoice()
        shop = ShopInfo(name="<script>alert(1)</script> Store", phone="9841000000")
        bill = BillMetadata(
            bill_number="INV-0099",
            issued_at="2026-12-08 14:00",
            customer_name="Hari & Sons",
            cashier="Gita",
        )

        html_a4 = render_html_invoice(calc, shop=shop, bill=bill, layout="a4", auto_print=True)
        assert "size: A4;" in html_a4
        assert "&lt;script&gt;alert(1)&lt;/script&gt; Store" in html_a4
        assert "Hari &amp; Sons" in html_a4
        assert "window.print()" in html_a4
        assert "Rs. 333.19" in html_a4

        # A4 carries the full per-line breakdown, including per-line VAT (27.19 on line 1)
        assert "<th class='num'>VAT</th>" in html_a4
        assert "<td class='num'>27.19</td>" in html_a4
        assert "Exclusive" in html_a4

        html_80 = render_html_invoice(calc, shop=shop, bill=bill, layout="80mm", auto_print=False)
        assert "size: 80mm auto;" in html_80
        assert "window.addEventListener('load'" not in html_80
        # 80mm drops Disc/Taxable/VAT columns so the table fits a ~74mm sheet
        assert "<th class='num'>VAT</th>" not in html_80
        assert "<th class='num'>Total</th>" in html_80
        assert "Rs. 333.19" in html_80

    def test_escpos_preview_decodes_with_payload_encoding(self) -> None:
        calc = calculate_invoice([InvoiceLineInput(description="Café", quantity=1, unit_price=50)])
        payload = render_escpos_receipt(calc, options=EscPosOptions(encoding="cp437"))
        assert "Café" in format_escpos_preview(payload, encoding="cp437")

    def test_html_empty_cart_and_invalid_layout(self) -> None:
        empty = calculate_invoice([])
        html_empty = render_html_invoice(empty, bill=BillMetadata(issued_at="2026-12-08 14:00"))
        assert "No line items" in html_empty

        with pytest.raises(ValueError):
            render_html_invoice(empty, layout="letter")  # type: ignore[arg-type]
