# Roadmap & Scope

## Implemented (v0.1.0)
- NPR formatting, parsing, and rounding (`Decimal`-safe)
- Nepali numbering system words (`en` and `ne`)
- ASCII ↔ Nepali digit conversion and Devanagari Unicode normalization
- Configurable VAT (`exclusive` and `inclusive`) and discounts
- Format-only Nepali mobile number validation and normalization
- Multi-line POS invoice calculator

## Planned (Future Releases)
- Bikram Sambat (BS) ↔ Gregorian (AD) calendar conversion with sourced/licensed datasets
- PAN format validation and address normalization helpers
- Receipt formatting and inventory movement helpers
- Optional FastAPI service and CLI adapters (kept outside core dependencies)
