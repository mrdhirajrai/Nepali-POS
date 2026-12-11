"""Domain exceptions for NepaliPOS Toolkit."""


class NepaliPOSError(Exception):
    """Base exception for all NepaliPOS Toolkit errors."""


class InvalidAmountError(NepaliPOSError, ValueError):
    """Raised when a monetary amount, quantity, or discount value is invalid."""


class InvalidTaxRateError(NepaliPOSError, ValueError):
    """Raised when a tax rate is invalid or out of allowed bounds."""


class InvalidPhoneNumberError(NepaliPOSError, ValueError):
    """Raised when a phone number fails format validation."""


class InvalidInvoiceError(NepaliPOSError, ValueError):
    """Raised when invoice inputs or totals are invalid."""
