"""Runnable quickstart example for NepaliPOS Toolkit v0.1.0."""

from nepalipos.currency import format_npr, npr_to_words
from nepalipos.pos import InvoiceLineInput, calculate_invoice
from nepalipos.tax import TaxMode, calculate_vat
from nepalipos.unicode import to_nepali_digits
from nepalipos.validation import validate_nepali_mobile


def main() -> None:
    print("Formatted NPR:", format_npr(125000))
    print("Amount in words (EN):", npr_to_words("125000.50", language="en"))
    print("Amount in words (NE):", npr_to_words("125000.50", language="ne"))
    print("Nepali digits:", to_nepali_digits("9841234567"))

    vat = calculate_vat(amount="1000.00", rate="13", mode=TaxMode.EXCLUSIVE)
    print("VAT exclusive total:", vat.total)

    phone = validate_nepali_mobile("+977 984-1234567")
    print("Mobile valid:", phone.is_valid, "E.164:", phone.e164)

    invoice = calculate_invoice(
        lines=[
            InvoiceLineInput(description="Masala Tea", quantity=2, unit_price="120.00"),
            InvoiceLineInput(description="Momo Plate", quantity=1, unit_price="250.00"),
        ],
        vat_rate="13",
    )
    print(
        "Invoice:",
        f"subtotal={invoice.taxable_subtotal}",
        f"vat={invoice.vat_total}",
        f"grand_total={invoice.grand_total}",
    )


if __name__ == "__main__":
    main()
