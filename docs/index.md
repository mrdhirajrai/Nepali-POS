# NepaliPOS Toolkit

**NepaliPOS Toolkit** is an offline-first, `Decimal`-safe Python (`3.11+`) library for Nepal-specific currency, taxation, Devanagari Unicode, phone validation, and POS invoice utilities.

## Version 0.1.0 (MVP) Modules

- `nepalipos.currency`: `format_npr`, `parse_npr`, `round_npr`, `to_decimal`, `number_to_words`, `npr_to_words`
- `nepalipos.unicode`: `to_nepali_digits`, `to_ascii_digits`, `normalize_devanagari`
- `nepalipos.tax`: `calculate_vat`, `apply_discount`, `TaxMode`, `TaxProfile`, `calculate_with_profile`
- `nepalipos.validation`: `validate_nepali_mobile`, `is_valid_nepali_mobile`, `normalize_nepali_mobile`
- `nepalipos.pos`: `calculate_invoice`, `InvoiceLineInput`, `InvoiceCalculation`
