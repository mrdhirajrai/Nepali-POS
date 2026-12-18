# NepaliPOS Toolkit

> Building Nepal-ready software, one utility at a time.

**NepaliPOS Toolkit** (`nepalipos-toolkit`) is an open-source, zero-dependency Python library for Nepal-specific software development: Nepali currency (NPR) formatting and number-to-words conversion, decimal-safe VAT and discount calculations, Devanagari Unicode digit utilities, Nepali mobile-number format validation, and POS invoice calculations.

It is designed as a clean, offline-first library (`Python 3.11+`) with strict type hints and `Decimal` arithmetic—never binary floating-point—for money and tax calculations.

## Current Status (v0.1.0 — MVP)

Implemented in `v0.1.0`:
- **Currency utilities (`nepalipos.currency`)**:
  - `format_npr`: NPR formatting with Nepali/South Asian digit grouping (`1,25,000.00`), optional Devanagari digits, configurable symbol and rounding.
  - `parse_npr`: Parse formatted NPR strings (including `Rs.`, `NPR`, `रु`, commas, and Nepali digits) into `Decimal`.
  - `round_npr` & `to_decimal`: Decimal-safe quantization and strict rejection of binary `float`.
  - `number_to_words` & `npr_to_words`: Nepali numbering system words (Thousand, Lakh, Crore, Arab, Kharab) in English (`"en"`) and Nepali Devanagari (`"ne"`).
- **Unicode utilities (`nepalipos.unicode`)**:
  - `to_nepali_digits` & `to_ascii_digits`: Lossless conversion between ASCII (`0-9`) and Nepali (`०-९`) digits.
  - `normalize_devanagari`: Safe Unicode normalization (`NFC`/`NFKC`) for Devanagari text.
- **Tax utilities (`nepalipos.tax`)**:
  - `calculate_vat`: Configurable VAT calculation supporting `TaxMode.EXCLUSIVE` and `TaxMode.INCLUSIVE`, structured `VatResult`, and `Decimal` precision.
  - `apply_discount`: Percentage and fixed-amount discount calculations.
- **Validation utilities (`nepalipos.validation`)**:
  - `validate_nepali_mobile`, `is_valid_nepali_mobile`, `normalize_nepali_mobile`: Format-only Nepali mobile number validation and normalization (`+977` E.164 and 10-digit national format).
- **POS utilities (`nepalipos.pos`)**:
  - `calculate_invoice`: Multi-line invoice subtotal, per-line/invoice-level discounts, VAT, and grand total calculator.

Planned for future releases (not yet implemented):
- Bikram Sambat (BS) ↔ Gregorian (AD) calendar conversion and holiday datasets (`nepalipos.calendar`)
- PAN format validation and business info helpers
- Receipt formatting and inventory movement helpers
- Optional REST API (FastAPI)

## Installation

```bash
pip install git+https://github.com/mrdhirajrai/Nepali-POS.git
```

For local development:

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

## Quick Start

### Command line

After installation, use the offline CLI from your terminal:

```text
$ nepalipos format 125000.5
Rs. 1,25,000.50
$ nepalipos words 125000.5
One Lakh Twenty-Five Thousand Rupees and Fifty Paisa Only
$ nepalipos vat 1000
VAT 130.00, total 1130.00
$ nepalipos phone "+977 984-1234567"
valid, +9779841234567
```

`vat` calculates tax on a tax-exclusive amount, using the library's default
rate unless you pass `--rate`. `phone` only checks and normalizes the format;
it does not look up the number. Use `nepalipos --help` or any subcommand's
`--help` for options.

### Desktop App (GUI)

If you prefer a graphical window instead of the command line, double-click **`NepaliPOS App.bat`** in the repository root (or run):

```powershell
.\.venv\Scripts\pythonw.exe apps\desktop\app.py
```

The desktop app runs offline on top of the core `nepalipos` library and provides tabs for **Currency & Words**, **VAT & Discount**, **Invoice Builder** (with **Preview / Print** supporting Plain-Text receipts, Thermal ESC/POS raw printing, and HTML/PDF invoices), **Mobile Validator**, and **Nepali Digits**.

### Python Library Usage

```python
from nepalipos.currency import format_npr, npr_to_words
from nepalipos.pos import InvoiceLineInput, calculate_invoice
from nepalipos.tax import TaxMode, calculate_vat
from nepalipos.unicode import to_nepali_digits
from nepalipos.validation import validate_nepali_mobile

print(format_npr(125000))
# Rs. 1,25,000.00

print(npr_to_words("125000.50", language="en"))
# One Lakh Twenty-Five Thousand Rupees and Fifty Paisa Only

vat = calculate_vat(amount="1000.00", rate="13", mode=TaxMode.EXCLUSIVE)
print(vat.vat_amount, vat.total)
# 130.00 1130.00

print(to_nepali_digits("9841234567"))
# ९८४१२३४५६७

phone = validate_nepali_mobile("+977 984-1234567")
print(phone.is_valid, phone.e164)
# True +9779841234567

invoice = calculate_invoice(
    lines=[
        InvoiceLineInput(description="Masala Tea", quantity=2, unit_price="120.00"),
        InvoiceLineInput(description="Momo Plate", quantity=1, unit_price="250.00"),
    ],
    vat_rate="13",
)
print(invoice.taxable_subtotal, invoice.vat_total, invoice.grand_total)
# 490.00 63.70 553.70
```

## Design Principles

- **No binary `float` for money:** Financial helpers reject `float` inputs (`TypeError`) so precision bugs cannot sneak in silently; pass `Decimal`, `int`, or decimal strings (`"1000.00"`).
- **Offline-first & zero core dependencies:** Core business logic requires no network calls, databases, or web frameworks.
- **Explicit assumptions:** Format-only validators (such as mobile number checks) do not claim SIM or government registry verification.

## Development & Quality Checks

```bash
ruff check src tests
ruff format --check src tests
mypy src
pytest --cov
```

## License

MIT License — see [LICENSE](LICENSE).
