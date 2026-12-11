"""POS invoice subtotal, discount, VAT, and grand total calculator."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from collections.abc import Sequence

from nepalipos.currency.rounding import MoneyInput, round_npr, to_decimal
from nepalipos.exceptions import InvalidAmountError, InvalidInvoiceError
from nepalipos.tax.discounts import DiscountType, apply_discount
from nepalipos.tax.vat import DEFAULT_NEPAL_VAT_RATE, TaxMode, calculate_vat


@dataclass(frozen=True, slots=True)
class InvoiceLineInput:
    """Input specification for a single invoice line item."""

    description: str
    quantity: MoneyInput
    unit_price: MoneyInput
    discount_rate: MoneyInput = Decimal("0")
    discount_amount: MoneyInput = Decimal("0")
    vat_rate: MoneyInput | None = None
    tax_exempt: bool = False


@dataclass(frozen=True, slots=True)
class InvoiceLineResult:
    """Calculated monetary breakdown for a single invoice line item."""

    description: str
    quantity: Decimal
    unit_price: Decimal
    gross_amount: Decimal
    line_discount_amount: Decimal
    invoice_discount_share: Decimal
    taxable_amount: Decimal
    vat_amount: Decimal
    line_total: Decimal
    vat_rate: Decimal
    tax_exempt: bool


@dataclass(frozen=True, slots=True)
class InvoiceCalculation:
    """Calculated invoice totals preserving ``taxable_subtotal + vat_total == grand_total``."""

    lines: tuple[InvoiceLineResult, ...]
    gross_subtotal: Decimal
    line_discount_total: Decimal
    invoice_discount_total: Decimal
    taxable_subtotal: Decimal
    vat_total: Decimal
    grand_total: Decimal
    currency: str
    default_vat_rate: Decimal
    tax_mode: TaxMode


@dataclass(frozen=True, slots=True)
class _PreparedLine:
    description: str
    quantity: Decimal
    unit_price: Decimal
    gross_amount: Decimal
    line_discount_amount: Decimal
    net_before_invoice_discount: Decimal
    effective_vat_rate: Decimal
    tax_exempt: bool


def _prepare_line(
    item: InvoiceLineInput,
    *,
    default_vat_rate: Decimal,
    decimals: int,
    rounding: str,
) -> _PreparedLine:
    quantity = to_decimal(item.quantity, field_name="quantity")
    if quantity < 0:
        raise InvalidInvoiceError(f"Line {item.description!r}: quantity cannot be negative.")

    unit_price = to_decimal(item.unit_price, field_name="unit_price")
    if unit_price < 0:
        raise InvalidInvoiceError(f"Line {item.description!r}: unit_price cannot be negative.")

    gross_amount = round_npr(
        quantity * unit_price,
        places=decimals,
        rounding=rounding,
        field_name="gross_amount",
    )

    disc_rate = to_decimal(item.discount_rate, field_name="discount_rate")
    disc_amt = to_decimal(item.discount_amount, field_name="discount_amount")

    if disc_rate < 0 or disc_amt < 0:
        raise InvalidInvoiceError(f"Line {item.description!r}: discount cannot be negative.")
    if disc_rate > 0 and disc_amt > 0:
        raise InvalidInvoiceError(
            f"Line {item.description!r}: specify either discount_rate or discount_amount, not both."
        )

    try:
        if disc_rate > 0:
            discount_res = apply_discount(
                gross_amount,
                disc_rate,
                discount_type=DiscountType.PERCENTAGE,
                decimals=decimals,
                rounding=rounding,
            )
        else:
            discount_res = apply_discount(
                gross_amount,
                disc_amt,
                discount_type=DiscountType.FIXED,
                decimals=decimals,
                rounding=rounding,
            )
    except InvalidAmountError as exc:
        raise InvalidInvoiceError(f"Line {item.description!r}: {exc}") from exc

    if item.tax_exempt:
        effective_vat_rate = Decimal("0")
    elif item.vat_rate is not None:
        effective_vat_rate = to_decimal(item.vat_rate, field_name="vat_rate")
        if effective_vat_rate < 0:
            raise InvalidInvoiceError(f"Line {item.description!r}: vat_rate cannot be negative.")
    else:
        effective_vat_rate = default_vat_rate

    return _PreparedLine(
        description=item.description,
        quantity=quantity,
        unit_price=unit_price,
        gross_amount=gross_amount,
        line_discount_amount=discount_res.discount_amount,
        net_before_invoice_discount=discount_res.net_amount,
        effective_vat_rate=effective_vat_rate,
        tax_exempt=item.tax_exempt,
    )


def _allocate_invoice_discount(
    prepared_lines: list[_PreparedLine],
    total_discount: Decimal,
    *,
    decimals: int,
    rounding: str,
) -> list[Decimal]:
    """Proportionally allocate an invoice-level discount across positive-net lines."""
    shares = [Decimal("0").quantize(Decimal(f"1e-{decimals}") if decimals else Decimal("1"))] * len(
        prepared_lines
    )
    if total_discount == 0:
        return shares

    net_sum = sum((line.net_before_invoice_discount for line in prepared_lines), start=Decimal("0"))
    if net_sum <= 0:
        return shares

    positive_indices = [
        idx for idx, line in enumerate(prepared_lines) if line.net_before_invoice_discount > 0
    ]
    allocated_so_far = Decimal("0")
    last_idx = positive_indices[-1]

    for idx in positive_indices[:-1]:
        proportion = prepared_lines[idx].net_before_invoice_discount / net_sum
        share = round_npr(
            total_discount * proportion,
            places=decimals,
            rounding=rounding,
            field_name="invoice_discount_share",
        )
        # Clamp share to line net amount in case of rounding up
        line_net = prepared_lines[idx].net_before_invoice_discount
        if share > line_net:
            share = line_net
        shares[idx] = share
        allocated_so_far += share

    shares[last_idx] = round_npr(
        total_discount - allocated_so_far,
        places=decimals,
        rounding=rounding,
        field_name="invoice_discount_share",
    )
    return shares


def calculate_invoice(
    lines: Sequence[InvoiceLineInput],
    *,
    vat_rate: MoneyInput = DEFAULT_NEPAL_VAT_RATE,
    tax_mode: TaxMode | Literal["exclusive", "inclusive"] = TaxMode.EXCLUSIVE,
    invoice_discount: MoneyInput = Decimal("0"),
    invoice_discount_type: DiscountType | Literal["percentage", "fixed"] = DiscountType.FIXED,
    currency: str = "NPR",
    decimals: int = 2,
    rounding: str = ROUND_HALF_UP,
) -> InvoiceCalculation:
    """Calculate line-by-line and overall invoice totals.

    Supports empty carts, per-line percentage or fixed discounts, proportional
    invoice-level discounts, per-line VAT overrides, tax-exempt lines, and
    both ``TaxMode.EXCLUSIVE`` and ``TaxMode.INCLUSIVE`` pricing.
    """
    resolved_mode = TaxMode(tax_mode)
    resolved_discount_type = DiscountType(invoice_discount_type)
    default_rate = to_decimal(vat_rate, field_name="vat_rate")
    if default_rate < 0:
        raise InvalidInvoiceError("Default vat_rate cannot be negative.")

    prepared = [
        _prepare_line(
            item,
            default_vat_rate=default_rate,
            decimals=decimals,
            rounding=rounding,
        )
        for item in lines
    ]

    net_subtotal = round_npr(
        sum((line.net_before_invoice_discount for line in prepared), start=Decimal("0")),
        places=decimals,
        rounding=rounding,
        field_name="net_subtotal",
    )

    try:
        inv_discount_res = apply_discount(
            net_subtotal,
            invoice_discount,
            discount_type=resolved_discount_type,
            decimals=decimals,
            rounding=rounding,
        )
    except InvalidAmountError as exc:
        raise InvalidInvoiceError(f"Invalid invoice discount: {exc}") from exc

    shares = _allocate_invoice_discount(
        prepared,
        inv_discount_res.discount_amount,
        decimals=decimals,
        rounding=rounding,
    )

    line_results: list[InvoiceLineResult] = []
    for line, share in zip(prepared, shares, strict=True):
        post_discount_amount = round_npr(
            line.net_before_invoice_discount - share,
            places=decimals,
            rounding=rounding,
            field_name="post_discount_amount",
        )
        vat_res = calculate_vat(
            post_discount_amount,
            rate=line.effective_vat_rate,
            mode=resolved_mode,
            decimals=decimals,
            rounding=rounding,
        )
        line_results.append(
            InvoiceLineResult(
                description=line.description,
                quantity=line.quantity,
                unit_price=line.unit_price,
                gross_amount=line.gross_amount,
                line_discount_amount=line.line_discount_amount,
                invoice_discount_share=share,
                taxable_amount=vat_res.base_amount,
                vat_amount=vat_res.vat_amount,
                line_total=vat_res.total,
                vat_rate=line.effective_vat_rate,
                tax_exempt=line.tax_exempt,
            )
        )

    zero = round_npr(0, places=decimals, rounding=rounding)
    gross_subtotal = sum((r.gross_amount for r in line_results), start=zero)
    line_discount_total = sum((r.line_discount_amount for r in line_results), start=zero)
    invoice_discount_total = sum((r.invoice_discount_share for r in line_results), start=zero)
    taxable_subtotal = sum((r.taxable_amount for r in line_results), start=zero)
    vat_total = sum((r.vat_amount for r in line_results), start=zero)
    grand_total = sum((r.line_total for r in line_results), start=zero)

    return InvoiceCalculation(
        lines=tuple(line_results),
        gross_subtotal=gross_subtotal,
        line_discount_total=line_discount_total,
        invoice_discount_total=invoice_discount_total,
        taxable_subtotal=taxable_subtotal,
        vat_total=vat_total,
        grand_total=grand_total,
        currency=currency,
        default_vat_rate=default_rate,
        tax_mode=resolved_mode,
    )
