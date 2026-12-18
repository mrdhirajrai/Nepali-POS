"""Offline command-line access to the core NepaliPOS helpers."""

from __future__ import annotations

import argparse
import sys
from decimal import DecimalException

from nepalipos.currency import format_npr, npr_to_words
from nepalipos.exceptions import NepaliPOSError
from nepalipos.tax import DEFAULT_NEPAL_VAT_RATE, calculate_vat
from nepalipos.validation import validate_nepali_mobile


def main(argv: list[str] | None = None) -> int:
    """Run a local currency, VAT, or mobile-number format command."""
    parser = argparse.ArgumentParser(prog="nepalipos", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    format_command = commands.add_parser("format", help="format a decimal amount as NPR")
    format_command.add_argument("amount", help="decimal amount, e.g. 125000.50")
    words_command = commands.add_parser("words", help="write an NPR amount in English words")
    words_command.add_argument("amount", help="decimal amount")
    vat_command = commands.add_parser("vat", help="calculate VAT on a tax-exclusive amount")
    vat_command.add_argument("amount", help="base amount before tax")
    vat_command.add_argument(
        "--rate", default=DEFAULT_NEPAL_VAT_RATE, help="tax percentage (default: %(default)s)"
    )
    phone_command = commands.add_parser("phone", help="validate a Nepali mobile number's format")
    phone_command.add_argument("number", help="mobile number (quote it if it contains spaces)")
    args = parser.parse_args(argv)

    try:
        if args.command == "format":
            print(format_npr(args.amount))
        elif args.command == "words":
            print(npr_to_words(args.amount))
        elif args.command == "vat":
            result = calculate_vat(args.amount, rate=args.rate)
            print(f"VAT {result.vat_amount}, total {result.total}")
        else:
            phone = validate_nepali_mobile(args.number)
            if not phone.is_valid:
                print(f"invalid: {phone.reason}", file=sys.stderr)
                return 1
            print(f"valid, {phone.e164}")
    except NepaliPOSError as exc:
        parser.error(str(exc))
    except DecimalException:
        parser.error("amount or result is too large to calculate at the supported precision")

    return 0
