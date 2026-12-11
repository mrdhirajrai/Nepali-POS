"""Format-only validation and normalization for Nepali mobile numbers.

Assumptions and limitations:
    - Checks formatting only; does NOT verify active SIM registration or carrier
      assignment (especially under Mobile Number Portability).
    - Expects 10-digit Nepali mobile numbers beginning with ``96``, ``97``, or
      ``98`` (optionally preceded by country code ``+977``, ``977``, or ``00977``).
    - Landline numbers (e.g., ``01-xxxxxxx``) are not treated as mobile numbers.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from nepalipos.exceptions import InvalidPhoneNumberError
from nepalipos.unicode.digits import to_ascii_digits

_SEPARATORS_RE = re.compile(r"[\s\-().]+")
_NATIONAL_MOBILE_RE = re.compile(r"^(96|97|98)\d{8}$")

_CARRIER_PREFIXES: tuple[tuple[tuple[str, ...], str], ...] = (
    (("984", "985", "986", "974", "975", "976"), "Nepal Telecom (NTC)"),
    (("980", "981", "982", "970"), "Ncell"),
    (("961", "962", "988"), "Smart Telecom"),
)


@dataclass(frozen=True, slots=True)
class PhoneValidationResult:
    """Result of validating a Nepali mobile phone number format."""

    is_valid: bool
    normalized: str | None = None
    e164: str | None = None
    carrier_hint: str | None = None
    reason: str | None = None


def _detect_carrier_hint(national_number: str) -> str | None:
    prefix3 = national_number[:3]
    for prefixes, name in _CARRIER_PREFIXES:
        if prefix3 in prefixes:
            return name
    return None


def validate_nepali_mobile(
    number: str,
    *,
    allow_nepali_digits: bool = True,
    allow_country_code: bool = True,
) -> PhoneValidationResult:
    """Validate and normalize a Nepali mobile phone number (format-only check)."""
    if not isinstance(number, str):
        raise TypeError(f"number must be a str, got {type(number).__name__}.")

    cleaned = number.strip()
    if not cleaned:
        return PhoneValidationResult(is_valid=False, reason="Phone number cannot be empty.")

    if allow_nepali_digits:
        cleaned = to_ascii_digits(cleaned)

    has_plus = cleaned.startswith("+")
    stripped = _SEPARATORS_RE.sub("", cleaned)

    if stripped.startswith("+"):
        if not allow_country_code:
            return PhoneValidationResult(
                is_valid=False,
                reason="Country code prefix is not allowed.",
            )
        body = stripped[1:]
        if not body.isdigit():
            return PhoneValidationResult(
                is_valid=False,
                reason="Phone number contains non-digit characters.",
            )
        if not body.startswith("977"):
            return PhoneValidationResult(
                is_valid=False,
                reason="Unsupported country code; expected +977 for Nepal.",
            )
        national = body[3:]
    else:
        if has_plus:
            return PhoneValidationResult(is_valid=False, reason="Invalid '+' prefix placement.")
        if not stripped.isdigit():
            return PhoneValidationResult(
                is_valid=False,
                reason="Phone number contains non-digit characters.",
            )
        national = stripped
        if allow_country_code:
            if national.startswith("00977"):
                national = national[5:]
            elif national.startswith("977") and len(national) == 13:
                national = national[3:]

    if len(national) != 10:
        return PhoneValidationResult(
            is_valid=False,
            reason=f"Expected 10-digit Nepali mobile number, got {len(national)} digits.",
        )

    if not _NATIONAL_MOBILE_RE.match(national):
        return PhoneValidationResult(
            is_valid=False,
            reason="Nepali mobile numbers must start with 96, 97, or 98.",
        )

    return PhoneValidationResult(
        is_valid=True,
        normalized=national,
        e164=f"+977{national}",
        carrier_hint=_detect_carrier_hint(national),
        reason=None,
    )


def is_valid_nepali_mobile(
    number: str,
    *,
    allow_nepali_digits: bool = True,
    allow_country_code: bool = True,
) -> bool:
    """Return True when ``number`` matches the Nepali mobile number format."""
    return validate_nepali_mobile(
        number,
        allow_nepali_digits=allow_nepali_digits,
        allow_country_code=allow_country_code,
    ).is_valid


def normalize_nepali_mobile(
    number: str,
    *,
    output_format: Literal["national", "e164"] = "national",
    allow_nepali_digits: bool = True,
    allow_country_code: bool = True,
) -> str:
    """Validate and return the normalized Nepali mobile number.

    Args:
        number: Raw input phone string.
        output_format: ``"national"`` (10 digits, e.g. ``9841234567``) or
            ``"e164"`` (``+9779841234567``).
        allow_nepali_digits: Accept Devanagari digits (०-९).
        allow_country_code: Accept ``+977``, ``977``, or ``00977`` prefixes.

    Raises:
        InvalidPhoneNumberError: If validation fails.
    """
    if output_format not in ("national", "e164"):
        raise ValueError(
            f"Unsupported output_format: {output_format!r}. Expected 'national' or 'e164'."
        )

    result = validate_nepali_mobile(
        number,
        allow_nepali_digits=allow_nepali_digits,
        allow_country_code=allow_country_code,
    )
    if not result.is_valid or result.normalized is None or result.e164 is None:
        raise InvalidPhoneNumberError(result.reason or "Invalid Nepali mobile number.")

    return result.normalized if output_format == "national" else result.e164
