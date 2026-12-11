"""NepaliPOS Toolkit: open-source Python utilities for Nepal-ready software."""

from nepalipos.exceptions import (
    InvalidAmountError,
    InvalidInvoiceError,
    InvalidPhoneNumberError,
    InvalidTaxRateError,
    NepaliPOSError,
)

__version__ = "0.1.0"

__all__ = [
    "InvalidAmountError",
    "InvalidInvoiceError",
    "InvalidPhoneNumberError",
    "InvalidTaxRateError",
    "NepaliPOSError",
    "__version__",
]
