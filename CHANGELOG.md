# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Offline `nepalipos` command for NPR formatting, words, VAT, and mobile-number format checks.

## [0.1.0] - 2026-12-11

### Added
- Initial project scaffolding (`pyproject.toml`, `src/` layout, `py.typed`, MIT license, GitHub templates, CI, MkDocs configuration).
- `nepalipos.exceptions`: Domain exception hierarchy (`NepaliPOSError` and specific subclasses).
- `nepalipos.currency`: `to_decimal`, `round_npr`, `format_npr`, `parse_npr`, `number_to_words`, and `npr_to_words` (English and Nepali Devanagari).
- `nepalipos.unicode`: `to_nepali_digits`, `to_ascii_digits`, and `normalize_devanagari`.
- `nepalipos.tax`: `calculate_vat`, `VatResult`, `TaxMode`, `apply_discount`, `DiscountResult`, and `DiscountType`.
- `nepalipos.validation`: `validate_nepali_mobile`, `is_valid_nepali_mobile`, `normalize_nepali_mobile`, and `PhoneValidationResult`.
- `nepalipos.pos`: `calculate_invoice`, `InvoiceLineInput`, `InvoiceLineResult`, and `InvoiceCalculation`.
- `nepalipos.pos`: receipt rendering — `render_text_receipt`, `render_html_invoice`, `render_escpos_receipt`, `format_escpos_preview`, `increment_bill_number`, `ShopInfo`, `BillMetadata`, `EscPosOptions`, and `HtmlLayout`.
- `apps/desktop`: Tkinter desktop demo app with receipt preview and printing (Windows printing via optional `pywin32`).