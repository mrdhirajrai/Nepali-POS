"""Receipt and invoice rendering helpers (plain-text, ESC/POS raw bytes, and HTML)."""

from __future__ import annotations

import html
import re
import textwrap
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Literal

from nepalipos.currency.formatter import format_npr
from nepalipos.currency.words import npr_to_words

if TYPE_CHECKING:
    from decimal import Decimal

    from nepalipos.pos.invoice import InvoiceCalculation

HtmlLayout = Literal["80mm", "a4"]

# Standard ESC/POS command sequences
ESC_INIT = b"\x1b@"
ESC_ALIGN_LEFT = b"\x1ba\x00"
ESC_ALIGN_CENTER = b"\x1ba\x01"
ESC_ALIGN_RIGHT = b"\x1ba\x02"
ESC_BOLD_ON = b"\x1bE\x01"
ESC_BOLD_OFF = b"\x1bE\x00"
GS_SIZE_NORMAL = b"\x1d!\x00"
GS_SIZE_DOUBLE_HEIGHT = b"\x1d!\x01"
GS_SIZE_DOUBLE_BOTH = b"\x1d!\x11"
GS_CUT_PARTIAL = b"\n\n\n\x1dV\x42\x00"
ESC_CASH_DRAWER_KICK = b"\x1bp\x00\x19\xfa"

_TRAILING_DIGITS_RE = re.compile(r"^(.*?)(\d+)$")


@dataclass(frozen=True, slots=True)
class ShopInfo:
    """Store / business header and footer details for receipts and invoices."""

    name: str = "NepaliPOS Store"
    address: str = "Kathmandu, Nepal"
    phone: str = ""
    pan_vat: str = ""
    footer_note: str = "Thank you for your business!"


@dataclass(frozen=True, slots=True)
class BillMetadata:
    """Per-bill metadata rendered on printed receipts and invoices."""

    bill_number: str = "INV-0001"
    issued_at: str = ""
    customer_name: str = ""
    cashier: str = ""


@dataclass(frozen=True, slots=True)
class EscPosOptions:
    """Formatting and hardware control options for ESC/POS thermal receipts."""

    columns: int = 42
    double_height_header: bool = True
    bold_total: bool = True
    cut_paper: bool = True
    open_cash_drawer: bool = False
    encoding: str = "cp437"


def increment_bill_number(bill_number: str) -> str:
    """Increment the trailing numeric portion of a bill/invoice number.

    Preserves zero padding (for example ``"INV-0009"`` -> ``"INV-0010"``).
    Appends ``"-2"`` when no trailing digits exist.
    """
    cleaned = bill_number.strip()
    if not cleaned:
        return "INV-0001"

    match = _TRAILING_DIGITS_RE.match(cleaned)
    if not match:
        return f"{cleaned}-2"

    prefix, digits = match.groups()
    next_val = int(digits) + 1
    return f"{prefix}{next_val:0{len(digits)}d}"


def _resolved_timestamp(bill: BillMetadata) -> str:
    if bill.issued_at.strip():
        return bill.issued_at.strip()
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def _center_text(text: str, width: int) -> list[str]:
    lines: list[str] = []
    for raw_line in text.splitlines() or [""]:
        wrapped = textwrap.wrap(raw_line.strip(), width=width) or [""]
        lines.extend(line.center(width) for line in wrapped)
    return lines


def _lr_line(left: str, right: str, width: int) -> str:
    if len(left) + len(right) + 1 <= width:
        return f"{left}{' ' * (width - len(left) - len(right))}{right}"
    max_left = max(1, width - len(right) - 1)
    truncated_left = left[:max_left]
    gap = max(1, width - len(truncated_left) - len(right))
    return f"{truncated_left}{' ' * gap}{right}"


def _build_receipt_body_lines(
    calculation: InvoiceCalculation,
    *,
    bill: BillMetadata,
    columns: int,
    include_words: bool,
) -> list[str]:
    if columns < 24:
        raise ValueError(f"Receipt width must be at least 24 columns, got {columns}.")

    sep = "-" * columns
    lines: list[str] = [
        sep,
        _lr_line(f"Bill: {bill.bill_number or '-'}", _resolved_timestamp(bill), columns),
    ]
    if bill.customer_name.strip():
        lines.append(f"Customer: {bill.customer_name.strip()}"[:columns])
    if bill.cashier.strip():
        lines.append(f"Cashier: {bill.cashier.strip()}"[:columns])
    lines.append(f"Tax Mode: {calculation.tax_mode.value.title()}"[:columns])
    lines.append(sep)

    lines.append(_lr_line("Item", "Amount", columns))
    lines.append(sep)

    if not calculation.lines:
        lines.append("(No items)".center(columns))
    else:
        for idx, item in enumerate(calculation.lines, start=1):
            label = f"{idx}. {item.description}"
            if item.tax_exempt:
                label = f"{label} [Exempt]"
            for wrapped_line in textwrap.wrap(label, width=columns) or [label]:
                lines.append(wrapped_line)

            qty_price = f"  {item.quantity} x {format_npr(item.unit_price, include_symbol=False)}"
            amt_str = format_npr(item.line_total, include_symbol=False)
            lines.append(_lr_line(qty_price, amt_str, columns))

            line_disc = item.line_discount_amount + item.invoice_discount_share
            if line_disc > 0:
                lines.append(
                    _lr_line(
                        "  Discount",
                        f"-{format_npr(line_disc, include_symbol=False)}",
                        columns,
                    )
                )

    lines.append(sep)
    lines.append(_lr_line("Gross Subtotal", format_npr(calculation.gross_subtotal), columns))
    if calculation.line_discount_total > 0:
        lines.append(
            _lr_line("Line Discounts", f"-{format_npr(calculation.line_discount_total)}", columns)
        )
    if calculation.invoice_discount_total > 0:
        lines.append(
            _lr_line(
                "Invoice Discount",
                f"-{format_npr(calculation.invoice_discount_total)}",
                columns,
            )
        )
    lines.append(_lr_line("Taxable Amount", format_npr(calculation.taxable_subtotal), columns))
    lines.append(
        _lr_line(
            f"VAT ({calculation.default_vat_rate}%)",
            format_npr(calculation.vat_total),
            columns,
        )
    )
    lines.append("=" * columns)
    lines.append(_lr_line("GRAND TOTAL", format_npr(calculation.grand_total), columns))
    lines.append("=" * columns)

    if include_words:
        words = f"In Words: {npr_to_words(calculation.grand_total, language='en')}"
        lines.extend(textwrap.wrap(words, width=columns))

    return lines


def render_text_receipt(
    calculation: InvoiceCalculation,
    *,
    shop: ShopInfo | None = None,
    bill: BillMetadata | None = None,
    columns: int = 42,
    include_words: bool = True,
) -> str:
    """Render a fixed-width plain-text POS receipt (e.g., 42 cols for 80mm, 32 for 58mm)."""
    if columns < 24:
        raise ValueError(f"Receipt width must be at least 24 columns, got {columns}.")

    resolved_shop = shop or ShopInfo()
    resolved_bill = bill or BillMetadata()

    out: list[str] = []
    if resolved_shop.name.strip():
        out.extend(_center_text(resolved_shop.name, columns))
    if resolved_shop.address.strip():
        out.extend(_center_text(resolved_shop.address, columns))
    if resolved_shop.phone.strip():
        out.extend(_center_text(f"Tel: {resolved_shop.phone.strip()}", columns))
    if resolved_shop.pan_vat.strip():
        out.extend(_center_text(f"PAN/VAT: {resolved_shop.pan_vat.strip()}", columns))

    out.extend(
        _build_receipt_body_lines(
            calculation,
            bill=resolved_bill,
            columns=columns,
            include_words=include_words,
        )
    )

    if resolved_shop.footer_note.strip():
        out.append("")
        out.extend(_center_text(resolved_shop.footer_note, columns))

    return "\n".join(out) + "\n"


def _encode_escpos_text(text: str, encoding: str) -> bytes:
    return text.encode(encoding, errors="replace")


def render_escpos_receipt(
    calculation: InvoiceCalculation,
    *,
    shop: ShopInfo | None = None,
    bill: BillMetadata | None = None,
    options: EscPosOptions | None = None,
    include_words: bool = True,
) -> bytes:
    """Generate raw ESC/POS command bytes for direct thermal printer output."""
    opts = options or EscPosOptions()
    if opts.columns < 24:
        raise ValueError(f"Receipt width must be at least 24 columns, got {opts.columns}.")

    resolved_shop = shop or ShopInfo()
    resolved_bill = bill or BillMetadata()

    buf = bytearray()
    buf.extend(ESC_INIT)

    if opts.open_cash_drawer:
        buf.extend(ESC_CASH_DRAWER_KICK)

    # Store header
    buf.extend(ESC_ALIGN_CENTER)
    if resolved_shop.name.strip():
        buf.extend(ESC_BOLD_ON)
        buf.extend(GS_SIZE_DOUBLE_BOTH if opts.double_height_header else GS_SIZE_NORMAL)
        buf.extend(_encode_escpos_text(resolved_shop.name.strip() + "\n", opts.encoding))
        buf.extend(GS_SIZE_NORMAL)
        buf.extend(ESC_BOLD_OFF)

    for detail in (
        resolved_shop.address.strip(),
        f"Tel: {resolved_shop.phone.strip()}" if resolved_shop.phone.strip() else "",
        f"PAN/VAT: {resolved_shop.pan_vat.strip()}" if resolved_shop.pan_vat.strip() else "",
    ):
        if detail:
            for line in textwrap.wrap(detail, width=opts.columns):
                buf.extend(_encode_escpos_text(line + "\n", opts.encoding))

    # Body lines
    buf.extend(ESC_ALIGN_LEFT)
    body_lines = _build_receipt_body_lines(
        calculation,
        bill=resolved_bill,
        columns=opts.columns,
        include_words=include_words,
    )
    total_prefix = "GRAND TOTAL"
    for line in body_lines:
        is_total_line = line.startswith(total_prefix)
        if is_total_line and opts.bold_total:
            buf.extend(ESC_BOLD_ON)
            buf.extend(GS_SIZE_DOUBLE_HEIGHT)
            buf.extend(_encode_escpos_text(line + "\n", opts.encoding))
            buf.extend(GS_SIZE_NORMAL)
            buf.extend(ESC_BOLD_OFF)
        else:
            buf.extend(_encode_escpos_text(line + "\n", opts.encoding))

    if resolved_shop.footer_note.strip():
        buf.extend(ESC_ALIGN_CENTER)
        buf.extend(b"\n")
        for line in textwrap.wrap(resolved_shop.footer_note.strip(), width=opts.columns):
            buf.extend(_encode_escpos_text(line + "\n", opts.encoding))

    if opts.cut_paper:
        buf.extend(GS_CUT_PARTIAL)
    else:
        buf.extend(b"\n\n")

    return bytes(buf)


def format_escpos_preview(payload: bytes, *, encoding: str = "cp437") -> str:
    """Create a human-readable diagnostic preview of raw ESC/POS bytes.

    ``encoding`` should match :attr:`EscPosOptions.encoding` used to build the payload.
    """
    tokens: list[tuple[bytes, str]] = [
        (ESC_INIT, "[ESC @ INIT]"),
        (ESC_CASH_DRAWER_KICK, "[ESC p OPEN CASH DRAWER]"),
        (ESC_ALIGN_CENTER, "[ALIGN CENTER]"),
        (ESC_ALIGN_LEFT, "[ALIGN LEFT]"),
        (ESC_ALIGN_RIGHT, "[ALIGN RIGHT]"),
        (ESC_BOLD_ON, "[BOLD ON]"),
        (ESC_BOLD_OFF, "[BOLD OFF]"),
        (GS_SIZE_DOUBLE_BOTH, "[SIZE 2x2]"),
        (GS_SIZE_DOUBLE_HEIGHT, "[SIZE 1x2]"),
        (GS_SIZE_NORMAL, "[SIZE 1x1]"),
        (GS_CUT_PARTIAL, "\n[GS V PARTIAL CUT]\n"),
    ]
    rendered = payload
    for seq, label in tokens:
        rendered = rendered.replace(seq, label.encode("ascii"))
    return rendered.decode(encoding, errors="replace")


def render_html_invoice(
    calculation: InvoiceCalculation,
    *,
    shop: ShopInfo | None = None,
    bill: BillMetadata | None = None,
    layout: HtmlLayout = "a4",
    auto_print: bool = False,
) -> str:
    """Generate a styled HTML invoice/receipt supporting ``'a4'`` and ``'80mm'`` layouts."""
    if layout not in ("a4", "80mm"):
        raise ValueError(f"Unsupported HTML layout: {layout!r}. Expected 'a4' or '80mm'.")

    resolved_shop = shop or ShopInfo()
    resolved_bill = bill or BillMetadata()
    issued_at = _resolved_timestamp(resolved_bill)

    esc = html.escape
    is_thermal = layout == "80mm"

    def _money(value: Decimal) -> str:
        return esc(format_npr(value, include_symbol=False))

    # A4 shows the full line breakdown; 80mm keeps only what fits on a ~74mm sheet.
    head_cells: tuple[str, ...]
    if is_thermal:
        head_cells = ("#", "Item", "Qty", "Rate", "Total")
    else:
        head_cells = ("#", "Description", "Qty", "Rate", "Disc", "Taxable", "VAT", "Total")
    header_html = "".join(
        f"<th>{cell}</th>" if cell in ("Item", "Description") else f"<th class='num'>{cell}</th>"
        for cell in head_cells
    )

    rows_html: list[str] = []
    if not calculation.lines:
        rows_html.append(
            f'<tr><td colspan="{len(head_cells)}" style="text-align:center;color:#666;">'
            "No line items</td></tr>"
        )
    else:
        for idx, line in enumerate(calculation.lines, start=1):
            total_disc = line.line_discount_amount + line.invoice_discount_share
            exempt_badge = " <small>(Exempt)</small>" if line.tax_exempt else ""
            cells = [
                f"<td class='num'>{idx}</td>",
                f"<td>{esc(line.description)}{exempt_badge}</td>",
                f"<td class='num'>{esc(str(line.quantity))}</td>",
                f"<td class='num'>{_money(line.unit_price)}</td>",
            ]
            if not is_thermal:
                cells += [
                    f"<td class='num'>{_money(total_disc)}</td>",
                    f"<td class='num'>{_money(line.taxable_amount)}</td>",
                    f"<td class='num'>{_money(line.vat_amount)}</td>",
                ]
            cells.append(f"<td class='num'>{_money(line.line_total)}</td>")
            rows_html.append(f"<tr>{''.join(cells)}</tr>")

    page_css = (
        "@page { size: 80mm auto; margin: 4mm; }"
        if is_thermal
        else "@page { size: A4; margin: 14mm; }"
    )
    container_width = "74mm" if is_thermal else "190mm"
    font_size = "11px" if is_thermal else "13px"

    discount_rows = ""
    if calculation.line_discount_total > 0:
        discount_rows += (
            f"<tr><th>Line Discounts</th>"
            f"<td class='num'>-{esc(format_npr(calculation.line_discount_total))}</td></tr>"
        )
    if calculation.invoice_discount_total > 0:
        discount_rows += (
            f"<tr><th>Invoice Discount</th>"
            f"<td class='num'>-{esc(format_npr(calculation.invoice_discount_total))}</td></tr>"
        )

    words_en = npr_to_words(calculation.grand_total, language="en")
    words_ne = npr_to_words(calculation.grand_total, language="ne")
    gross_str = esc(format_npr(calculation.gross_subtotal))
    taxable_str = esc(format_npr(calculation.taxable_subtotal))
    vat_rate_str = esc(str(calculation.default_vat_rate))
    vat_total_str = esc(format_npr(calculation.vat_total))
    grand_str = esc(format_npr(calculation.grand_total))

    meta_parts = [
        f"<div><strong>Bill No:</strong> {esc(resolved_bill.bill_number or '-')}</div>",
        f"<div><strong>Date:</strong> {esc(issued_at)}</div>",
        f"<div><strong>Tax Mode:</strong> {esc(calculation.tax_mode.value.title())}</div>",
    ]
    if resolved_bill.customer_name.strip():
        meta_parts.append(
            f"<div><strong>Customer:</strong> {esc(resolved_bill.customer_name.strip())}</div>"
        )
    if resolved_bill.cashier.strip():
        meta_parts.append(
            f"<div><strong>Cashier:</strong> {esc(resolved_bill.cashier.strip())}</div>"
        )

    shop_details: list[str] = []
    if resolved_shop.address.strip():
        shop_details.append(f"<div>{esc(resolved_shop.address.strip())}</div>")
    if resolved_shop.phone.strip():
        shop_details.append(f"<div>Tel: {esc(resolved_shop.phone.strip())}</div>")
    if resolved_shop.pan_vat.strip():
        shop_details.append(f"<div>PAN / VAT No: {esc(resolved_shop.pan_vat.strip())}</div>")

    print_script = (
        "<script>window.addEventListener('load', function(){ window.print(); });</script>"
        if auto_print
        else ""
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Invoice {esc(resolved_bill.bill_number)}</title>
<style>
  {page_css}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: "Segoe UI", "Nirmala UI", Arial, sans-serif;
    font-size: {font_size};
    color: #111827;
    margin: 0;
    padding: 16px;
    background: #f3f4f6;
  }}
  .sheet {{
    width: {container_width};
    max-width: 100%;
    margin: 0 auto;
    background: #ffffff;
    padding: {"10px" if is_thermal else "24px"};
    border: 1px solid #e5e7eb;
  }}
  .header {{
    text-align: center;
    border-bottom: 2px solid #111827;
    padding-bottom: 8px;
    margin-bottom: 10px;
  }}
  .header h1 {{
    margin: 0 0 4px 0;
    font-size: {"15px" if is_thermal else "20px"};
  }}
  .meta {{
    display: grid;
    grid-template-columns: {"1fr" if is_thermal else "1fr 1fr"};
    gap: 4px 12px;
    margin-bottom: 10px;
    font-size: {"10px" if is_thermal else "12px"};
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    margin-bottom: 10px;
  }}
  th, td {{
    border-bottom: 1px solid #d1d5db;
    padding: {"4px 3px" if is_thermal else "7px 6px"};
    text-align: left;
  }}
  th {{
    background: #f9fafb;
    font-weight: 600;
  }}
  .num {{
    text-align: right;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
  }}
  .totals {{
    width: {"100%" if is_thermal else "52%"};
    margin-left: auto;
  }}
  .totals th {{
    background: transparent;
    font-weight: 500;
  }}
  .grand td, .grand th {{
    font-size: {"13px" if is_thermal else "15px"};
    font-weight: 700;
    border-top: 2px solid #111827;
    border-bottom: 2px solid #111827;
  }}
  .words {{
    margin-top: 8px;
    padding: 6px 8px;
    background: #f9fafb;
    border-left: 3px solid #111827;
    font-size: {"10px" if is_thermal else "12px"};
  }}
  .footer {{
    margin-top: 12px;
    text-align: center;
    color: #4b5563;
    font-size: {"10px" if is_thermal else "12px"};
  }}
  .toolbar {{
    text-align: center;
    margin-bottom: 10px;
  }}
  .toolbar button {{
    padding: 6px 14px;
    cursor: pointer;
  }}
  @media print {{
    body {{ background: #ffffff; padding: 0; }}
    .sheet {{ border: none; width: 100%; padding: 0; }}
    .toolbar {{ display: none; }}
  }}
</style>
</head>
<body>
  <div class="toolbar">
    <button onclick="window.print()">Print / Save as PDF</button>
  </div>
  <div class="sheet">
    <div class="header">
      <h1>{esc(resolved_shop.name)}</h1>
      {"".join(shop_details)}
    </div>
    <div class="meta">
      {"".join(meta_parts)}
    </div>
    <table>
      <thead>
        <tr>{header_html}</tr>
      </thead>
      <tbody>
        {"".join(rows_html)}
      </tbody>
    </table>
    <table class="totals">
      <tr><th>Gross Subtotal</th><td class="num">{gross_str}</td></tr>
      {discount_rows}
      <tr><th>Taxable Subtotal</th><td class="num">{taxable_str}</td></tr>
      <tr><th>VAT ({vat_rate_str}%)</th><td class="num">{vat_total_str}</td></tr>
      <tr class="grand"><th>Grand Total</th><td class="num">{grand_str}</td></tr>
    </table>
    <div class="words">
      <div><strong>Amount in Words (EN):</strong> {esc(words_en)}</div>
      <div><strong>शब्दमा (NE):</strong> {esc(words_ne)}</div>
    </div>
    <div class="footer">{esc(resolved_shop.footer_note)}</div>
  </div>
  {print_script}
</body>
</html>
"""
