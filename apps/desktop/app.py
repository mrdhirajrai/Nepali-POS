"""Desktop GUI application for NepaliPOS Toolkit (Tkinter / ttk).

Kept outside the core ``nepalipos`` library so ``nepalipos`` remains UI-free
and dependency-free while providing an easy-to-use Windows desktop app.
"""

from __future__ import annotations

import ctypes
import sys
import tkinter as tk
from pathlib import Path
from tkinter import ttk
from typing import TYPE_CHECKING, Literal

_REPO_ROOT = str(Path(__file__).resolve().parents[2])
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from apps.desktop.config import DesktopPrintConfig, load_config  # noqa: E402
from apps.desktop.preview_dialog import PrintPreviewDialog  # noqa: E402
from nepalipos.currency import format_npr, npr_to_words, parse_npr  # noqa: E402
from nepalipos.exceptions import NepaliPOSError  # noqa: E402
from nepalipos.pos import InvoiceCalculation, InvoiceLineInput, calculate_invoice  # noqa: E402
from nepalipos.tax import DiscountType, TaxMode, apply_discount, calculate_vat  # noqa: E402
from nepalipos.unicode import (  # noqa: E402
    normalize_devanagari,
    to_ascii_digits,
    to_nepali_digits,
)
from nepalipos.validation import validate_nepali_mobile  # noqa: E402

if TYPE_CHECKING:
    from collections.abc import Callable

FontSpec = tuple[str, int] | tuple[str, int, str]

FONT_BODY: FontSpec = ("Segoe UI", 10)
FONT_DEVANAGARI: FontSpec = ("Nirmala UI", 10)
FONT_HEADING: FontSpec = ("Segoe UI", 11, "bold")
FONT_TOTAL: FontSpec = ("Segoe UI", 13, "bold")


def _enable_dpi_awareness() -> None:
    """Improve sharpness on Windows high-DPI screens without failing on other OSes."""
    try:
        shcore = getattr(ctypes, "windll", None)
        if shcore is not None and hasattr(shcore, "shcore"):
            shcore.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


class NepaliPOSApp(tk.Tk):
    """Main Tkinter desktop window for NepaliPOS Toolkit v0.1.0."""

    def __init__(self, *, config_path: Path | None = None) -> None:
        super().__init__()
        self.title("NepaliPOS Toolkit — Desktop App (v0.1.0)")
        self.geometry("920x680")
        self.minsize(800, 600)

        self._config_path = config_path
        self._print_config = load_config(config_path)
        self._configure_styles()
        self._invoice_items: list[InvoiceLineInput] = []
        self._last_invoice_calc: InvoiceCalculation | None = None
        self._build_layout()

    def _configure_styles(self) -> None:
        style = ttk.Style(self)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure(".", font=FONT_BODY)
        style.configure("Heading.TLabel", font=FONT_HEADING)
        style.configure("Total.TLabel", font=FONT_TOTAL, foreground="#0f5132")
        style.configure("Error.TLabel", foreground="#b02a37")
        style.configure("Success.TLabel", foreground="#0f5132")
        style.configure("Muted.TLabel", foreground="#555555")
        style.configure("TNotebook.Tab", padding=(12, 6))

    def _copy_to_clipboard(self, text: str, status_var: tk.StringVar | None = None) -> None:
        self.clipboard_clear()
        self.clipboard_append(text)
        self.update_idletasks()
        if status_var is not None:
            status_var.set("Copied to clipboard.")

    def _make_copy_cmd(
        self, var: tk.StringVar, status_var: tk.StringVar | None = None
    ) -> Callable[[], None]:
        def _copy() -> None:
            self._copy_to_clipboard(var.get(), status_var)

        return _copy

    def _build_layout(self) -> None:
        container = ttk.Frame(self, padding=12)
        container.pack(fill=tk.BOTH, expand=True)

        header = ttk.Frame(container)
        header.pack(fill=tk.X, pady=(0, 8))
        ttk.Label(header, text="NepaliPOS Toolkit", font=("Segoe UI", 15, "bold")).pack(
            side=tk.LEFT
        )
        ttk.Label(
            header,
            text="Decimal-safe NPR currency, VAT, invoicing, Nepali digits & mobile validation",
            style="Muted.TLabel",
        ).pack(side=tk.LEFT, padx=(12, 0), pady=(4, 0))

        notebook = ttk.Notebook(container)
        notebook.pack(fill=tk.BOTH, expand=True)

        currency_tab = ttk.Frame(notebook, padding=12)
        vat_tab = ttk.Frame(notebook, padding=12)
        invoice_tab = ttk.Frame(notebook, padding=12)
        phone_tab = ttk.Frame(notebook, padding=12)
        unicode_tab = ttk.Frame(notebook, padding=12)

        notebook.add(currency_tab, text="Currency & Words")
        notebook.add(vat_tab, text="VAT & Discount")
        notebook.add(invoice_tab, text="Invoice Builder")
        notebook.add(phone_tab, text="Mobile Validator")
        notebook.add(unicode_tab, text="Nepali Digits")

        self._build_currency_tab(currency_tab)
        self._build_vat_tab(vat_tab)
        self._build_invoice_tab(invoice_tab)
        self._build_phone_tab(phone_tab)
        self._build_unicode_tab(unicode_tab)

    # ------------------------------------------------------------------
    # Tab 1: Currency & Words
    # ------------------------------------------------------------------
    def _build_currency_tab(self, parent: ttk.Frame) -> None:
        format_frame = ttk.LabelFrame(parent, text="Format NPR & Convert to Words", padding=12)
        format_frame.pack(fill=tk.X, pady=(0, 12))

        controls = ttk.Frame(format_frame)
        controls.pack(fill=tk.X)

        ttk.Label(controls, text="Amount:").grid(row=0, column=0, sticky=tk.W, padx=(0, 6))
        self.curr_amount_var = tk.StringVar(value="125000.50")
        ttk.Entry(controls, textvariable=self.curr_amount_var, width=22).grid(
            row=0, column=1, sticky=tk.W, padx=(0, 14)
        )

        ttk.Label(controls, text="Symbol:").grid(row=0, column=2, sticky=tk.W, padx=(0, 6))
        self.curr_symbol_var = tk.StringVar(value="Rs.")
        ttk.Combobox(
            controls,
            textvariable=self.curr_symbol_var,
            values=("Rs.", "NPR", "रु."),
            width=8,
            state="readonly",
        ).grid(row=0, column=3, sticky=tk.W, padx=(0, 14))

        self.curr_nepali_digits_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            controls, text="Nepali digits (०-९)", variable=self.curr_nepali_digits_var
        ).grid(row=0, column=4, sticky=tk.W, padx=(0, 12))

        self.curr_only_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(controls, text="Include 'Only / मात्र'", variable=self.curr_only_var).grid(
            row=0, column=5, sticky=tk.W, padx=(0, 12)
        )

        ttk.Button(controls, text="Convert", command=self._run_currency).grid(
            row=0, column=6, sticky=tk.E
        )

        self.curr_error_var = tk.StringVar()
        ttk.Label(format_frame, textvariable=self.curr_error_var, style="Error.TLabel").pack(
            anchor=tk.W, pady=(6, 0)
        )

        results = ttk.Frame(format_frame)
        results.pack(fill=tk.X, pady=(8, 0))
        results.columnconfigure(1, weight=1)

        self.curr_formatted_var = tk.StringVar()
        self.curr_words_en_var = tk.StringVar()
        self.curr_words_ne_var = tk.StringVar()

        rows: list[tuple[str, tk.StringVar, FontSpec]] = [
            ("Formatted:", self.curr_formatted_var, FONT_HEADING),
            ("English Words:", self.curr_words_en_var, FONT_BODY),
            ("Nepali Words:", self.curr_words_ne_var, FONT_DEVANAGARI),
        ]
        for idx, (label, var, font_spec) in enumerate(rows):
            ttk.Label(results, text=label).grid(row=idx, column=0, sticky=tk.W, pady=4, padx=(0, 8))
            entry = ttk.Entry(results, textvariable=var, state="readonly", font=font_spec)
            entry.grid(row=idx, column=1, sticky=tk.EW, pady=4, padx=(0, 8))
            ttk.Button(
                results,
                text="Copy",
                command=self._make_copy_cmd(var, self.curr_error_var),
            ).grid(row=idx, column=2, pady=4)

        # Parser section
        parse_frame = ttk.LabelFrame(parent, text="Parse Formatted NPR String", padding=12)
        parse_frame.pack(fill=tk.X)

        parse_row = ttk.Frame(parse_frame)
        parse_row.pack(fill=tk.X)
        ttk.Label(parse_row, text="Formatted Text:").pack(side=tk.LEFT, padx=(0, 8))
        self.parse_input_var = tk.StringVar(value="रु. १,२५,०००.५०")
        ttk.Entry(
            parse_row, textvariable=self.parse_input_var, width=28, font=FONT_DEVANAGARI
        ).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Button(parse_row, text="Parse to Decimal", command=self._run_parse_npr).pack(
            side=tk.LEFT, padx=(0, 12)
        )
        self.parse_output_var = tk.StringVar()
        ttk.Label(parse_row, textvariable=self.parse_output_var, style="Heading.TLabel").pack(
            side=tk.LEFT
        )

        self._run_currency()
        self._run_parse_npr()

    def _run_currency(self) -> None:
        self.curr_error_var.set("")
        raw = self.curr_amount_var.get()
        try:
            formatted = format_npr(
                raw,
                symbol=self.curr_symbol_var.get(),
                nepali_digits=self.curr_nepali_digits_var.get(),
            )
            words_en = npr_to_words(raw, language="en", include_only=self.curr_only_var.get())
            words_ne = npr_to_words(raw, language="ne", include_only=self.curr_only_var.get())
        except (NepaliPOSError, TypeError, ValueError) as exc:
            self.curr_error_var.set(str(exc))
            return
        self.curr_formatted_var.set(formatted)
        self.curr_words_en_var.set(words_en)
        self.curr_words_ne_var.set(words_ne)

    def _run_parse_npr(self) -> None:
        try:
            parsed = parse_npr(self.parse_input_var.get())
            self.parse_output_var.set(f"Decimal: {parsed}")
        except (NepaliPOSError, TypeError, ValueError) as exc:
            self.parse_output_var.set(f"Error: {exc}")

    # ------------------------------------------------------------------
    # Tab 2: VAT & Discount
    # ------------------------------------------------------------------
    def _build_vat_tab(self, parent: ttk.Frame) -> None:
        vat_frame = ttk.LabelFrame(parent, text="VAT Calculator", padding=12)
        vat_frame.pack(fill=tk.X, pady=(0, 12))

        row = ttk.Frame(vat_frame)
        row.pack(fill=tk.X)

        ttk.Label(row, text="Amount:").pack(side=tk.LEFT, padx=(0, 6))
        self.vat_amount_var = tk.StringVar(value="1000.00")
        ttk.Entry(row, textvariable=self.vat_amount_var, width=16).pack(side=tk.LEFT, padx=(0, 12))

        ttk.Label(row, text="VAT Rate (%):").pack(side=tk.LEFT, padx=(0, 6))
        self.vat_rate_var = tk.StringVar(value="13")
        ttk.Entry(row, textvariable=self.vat_rate_var, width=8).pack(side=tk.LEFT, padx=(0, 12))

        self.vat_mode_var = tk.StringVar(value=TaxMode.EXCLUSIVE.value)
        ttk.Radiobutton(
            row,
            text="Exclusive (add VAT)",
            variable=self.vat_mode_var,
            value=TaxMode.EXCLUSIVE.value,
        ).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Radiobutton(
            row,
            text="Inclusive (extract VAT)",
            variable=self.vat_mode_var,
            value=TaxMode.INCLUSIVE.value,
        ).pack(side=tk.LEFT, padx=(0, 12))

        ttk.Button(row, text="Calculate VAT", command=self._run_vat).pack(side=tk.LEFT)

        self.vat_error_var = tk.StringVar()
        ttk.Label(vat_frame, textvariable=self.vat_error_var, style="Error.TLabel").pack(
            anchor=tk.W, pady=(6, 0)
        )

        out = ttk.Frame(vat_frame)
        out.pack(fill=tk.X, pady=(6, 0))
        self.vat_base_var = tk.StringVar()
        self.vat_tax_var = tk.StringVar()
        self.vat_total_var = tk.StringVar()

        ttk.Label(out, text="Base Amount:").grid(row=0, column=0, sticky=tk.W, padx=(0, 8), pady=2)
        ttk.Label(out, textvariable=self.vat_base_var, style="Heading.TLabel").grid(
            row=0, column=1, sticky=tk.W, pady=2
        )
        ttk.Label(out, text="VAT Amount:").grid(row=1, column=0, sticky=tk.W, padx=(0, 8), pady=2)
        ttk.Label(out, textvariable=self.vat_tax_var, style="Heading.TLabel").grid(
            row=1, column=1, sticky=tk.W, pady=2
        )
        ttk.Label(out, text="Grand Total:").grid(row=2, column=0, sticky=tk.W, padx=(0, 8), pady=2)
        ttk.Label(out, textvariable=self.vat_total_var, style="Total.TLabel").grid(
            row=2, column=1, sticky=tk.W, pady=2
        )

        # Discount Calculator
        disc_frame = ttk.LabelFrame(parent, text="Discount Calculator", padding=12)
        disc_frame.pack(fill=tk.X)

        drow = ttk.Frame(disc_frame)
        drow.pack(fill=tk.X)
        ttk.Label(drow, text="Amount:").pack(side=tk.LEFT, padx=(0, 6))
        self.disc_amount_var = tk.StringVar(value="2500.00")
        ttk.Entry(drow, textvariable=self.disc_amount_var, width=16).pack(
            side=tk.LEFT, padx=(0, 12)
        )

        ttk.Label(drow, text="Discount:").pack(side=tk.LEFT, padx=(0, 6))
        self.disc_value_var = tk.StringVar(value="10")
        ttk.Entry(drow, textvariable=self.disc_value_var, width=10).pack(side=tk.LEFT, padx=(0, 12))

        self.disc_type_var = tk.StringVar(value=DiscountType.PERCENTAGE.value)
        ttk.Radiobutton(
            drow,
            text="Percentage (%)",
            variable=self.disc_type_var,
            value=DiscountType.PERCENTAGE.value,
        ).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Radiobutton(
            drow, text="Fixed (NPR)", variable=self.disc_type_var, value=DiscountType.FIXED.value
        ).pack(side=tk.LEFT, padx=(0, 12))
        ttk.Button(drow, text="Apply Discount", command=self._run_discount).pack(side=tk.LEFT)

        self.disc_error_var = tk.StringVar()
        ttk.Label(disc_frame, textvariable=self.disc_error_var, style="Error.TLabel").pack(
            anchor=tk.W, pady=(6, 0)
        )
        self.disc_result_var = tk.StringVar()
        ttk.Label(disc_frame, textvariable=self.disc_result_var, style="Heading.TLabel").pack(
            anchor=tk.W, pady=(4, 0)
        )

        self._run_vat()
        self._run_discount()

    def _run_vat(self) -> None:
        self.vat_error_var.set("")
        try:
            res = calculate_vat(
                self.vat_amount_var.get(),
                rate=self.vat_rate_var.get(),
                mode=TaxMode(self.vat_mode_var.get()),
            )
        except (NepaliPOSError, TypeError, ValueError) as exc:
            self.vat_error_var.set(str(exc))
            return
        self.vat_base_var.set(f"{format_npr(res.base_amount)}  ({res.base_amount})")
        self.vat_tax_var.set(f"{format_npr(res.vat_amount)}  ({res.vat_amount} @ {res.rate}%)")
        self.vat_total_var.set(f"{format_npr(res.total)}  ({res.total})")

    def _run_discount(self) -> None:
        self.disc_error_var.set("")
        try:
            res = apply_discount(
                self.disc_amount_var.get(),
                self.disc_value_var.get(),
                discount_type=DiscountType(self.disc_type_var.get()),
            )
        except (NepaliPOSError, TypeError, ValueError) as exc:
            self.disc_error_var.set(str(exc))
            return
        self.disc_result_var.set(
            f"Discount: {format_npr(res.discount_amount)}   |   "
            f"Net Payable: {format_npr(res.net_amount)}"
        )

    # ------------------------------------------------------------------
    # Tab 3: Invoice Builder
    # ------------------------------------------------------------------
    def _build_invoice_tab(self, parent: ttk.Frame) -> None:
        add_frame = ttk.LabelFrame(parent, text="Add Line Item", padding=10)
        add_frame.pack(fill=tk.X, pady=(0, 8))

        self.inv_desc_var = tk.StringVar(value="Masala Tea")
        self.inv_qty_var = tk.StringVar(value="2")
        self.inv_price_var = tk.StringVar(value="120.00")
        self.inv_line_disc_var = tk.StringVar(value="0")
        self.inv_line_disc_mode_var = tk.StringVar(value="%")
        self.inv_exempt_var = tk.BooleanVar(value=False)

        ttk.Label(add_frame, text="Item:").grid(row=0, column=0, sticky=tk.W, padx=(0, 4))
        ttk.Entry(add_frame, textvariable=self.inv_desc_var, width=22).grid(
            row=0, column=1, padx=(0, 10)
        )
        ttk.Label(add_frame, text="Qty:").grid(row=0, column=2, sticky=tk.W, padx=(0, 4))
        ttk.Entry(add_frame, textvariable=self.inv_qty_var, width=7).grid(
            row=0, column=3, padx=(0, 10)
        )
        ttk.Label(add_frame, text="Unit Price:").grid(row=0, column=4, sticky=tk.W, padx=(0, 4))
        ttk.Entry(add_frame, textvariable=self.inv_price_var, width=10).grid(
            row=0, column=5, padx=(0, 10)
        )
        ttk.Label(add_frame, text="Disc:").grid(row=0, column=6, sticky=tk.W, padx=(0, 4))
        ttk.Entry(add_frame, textvariable=self.inv_line_disc_var, width=7).grid(
            row=0, column=7, padx=(0, 4)
        )
        ttk.Combobox(
            add_frame,
            textvariable=self.inv_line_disc_mode_var,
            values=("%", "NPR"),
            width=5,
            state="readonly",
        ).grid(row=0, column=8, padx=(0, 10))
        ttk.Checkbutton(add_frame, text="Tax Exempt", variable=self.inv_exempt_var).grid(
            row=0, column=9, padx=(0, 10)
        )
        ttk.Button(add_frame, text="Add Item", command=self._add_invoice_item).grid(
            row=0, column=10
        )

        # Table
        table_frame = ttk.Frame(parent)
        table_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 8))

        columns = ("desc", "qty", "price", "disc", "taxable", "vat", "total")
        self.inv_tree = ttk.Treeview(table_frame, columns=columns, show="headings", height=8)
        headings: list[tuple[str, str, int, Literal["w", "e"]]] = [
            ("desc", "Description", 190, tk.W),
            ("qty", "Qty", 65, tk.E),
            ("price", "Unit Price", 95, tk.E),
            ("disc", "Discount", 95, tk.E),
            ("taxable", "Taxable", 105, tk.E),
            ("vat", "VAT", 95, tk.E),
            ("total", "Line Total", 110, tk.E),
        ]
        for col, title, width, anchor in headings:
            self.inv_tree.heading(col, text=title)
            self.inv_tree.column(col, width=width, anchor=anchor)

        scroll = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=self.inv_tree.yview)
        self.inv_tree.configure(yscrollcommand=scroll.set)
        self.inv_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)

        # Invoice settings & actions
        settings = ttk.Frame(parent)
        settings.pack(fill=tk.X, pady=(0, 8))

        ttk.Button(settings, text="Remove Selected", command=self._remove_invoice_item).pack(
            side=tk.LEFT, padx=(0, 6)
        )
        ttk.Button(settings, text="Clear All", command=self._clear_invoice_items).pack(
            side=tk.LEFT, padx=(0, 16)
        )

        ttk.Label(settings, text="VAT %:").pack(side=tk.LEFT, padx=(0, 4))
        self.inv_vat_var = tk.StringVar(value="13")
        ttk.Entry(settings, textvariable=self.inv_vat_var, width=6).pack(side=tk.LEFT, padx=(0, 12))

        ttk.Label(settings, text="Mode:").pack(side=tk.LEFT, padx=(0, 4))
        self.inv_mode_var = tk.StringVar(value=TaxMode.EXCLUSIVE.value)
        ttk.Combobox(
            settings,
            textvariable=self.inv_mode_var,
            values=(TaxMode.EXCLUSIVE.value, TaxMode.INCLUSIVE.value),
            width=10,
            state="readonly",
        ).pack(side=tk.LEFT, padx=(0, 12))

        ttk.Label(settings, text="Invoice Disc:").pack(side=tk.LEFT, padx=(0, 4))
        self.inv_disc_var = tk.StringVar(value="0")
        ttk.Entry(settings, textvariable=self.inv_disc_var, width=8).pack(side=tk.LEFT, padx=(0, 4))
        self.inv_disc_type_var = tk.StringVar(value=DiscountType.FIXED.value)
        ttk.Combobox(
            settings,
            textvariable=self.inv_disc_type_var,
            values=(DiscountType.FIXED.value, DiscountType.PERCENTAGE.value),
            width=11,
            state="readonly",
        ).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Button(settings, text="Recalculate", command=self._recalculate_invoice).pack(
            side=tk.LEFT
        )

        # Totals summary
        summary = ttk.LabelFrame(parent, text="Invoice Summary", padding=10)
        summary.pack(fill=tk.X)

        self.inv_error_var = tk.StringVar()
        ttk.Label(summary, textvariable=self.inv_error_var, style="Error.TLabel").pack(anchor=tk.W)

        self.inv_summary_var = tk.StringVar()
        ttk.Label(summary, textvariable=self.inv_summary_var).pack(anchor=tk.W)

        bottom_row = ttk.Frame(summary)
        bottom_row.pack(fill=tk.X, pady=(6, 0))
        self.inv_grand_total_var = tk.StringVar()
        ttk.Label(bottom_row, textvariable=self.inv_grand_total_var, style="Total.TLabel").pack(
            side=tk.LEFT
        )
        ttk.Button(bottom_row, text="Copy Summary", command=self._copy_invoice_summary).pack(
            side=tk.RIGHT
        )
        ttk.Button(bottom_row, text="Preview / Print", command=self._open_print_preview).pack(
            side=tk.RIGHT, padx=(0, 8)
        )

        self.inv_words_var = tk.StringVar()
        ttk.Label(summary, textvariable=self.inv_words_var, style="Muted.TLabel").pack(
            anchor=tk.W, pady=(4, 0)
        )

        # Seed with a realistic sample cart so the user sees it working immediately
        self._invoice_items.extend(
            [
                InvoiceLineInput(description="Masala Tea", quantity=2, unit_price="120.00"),
                InvoiceLineInput(description="Momo Plate", quantity=1, unit_price="250.00"),
            ]
        )
        self._recalculate_invoice()

    def _add_invoice_item(self) -> None:
        self.inv_error_var.set("")
        desc = self.inv_desc_var.get().strip()
        if not desc:
            self.inv_error_var.set("Item description cannot be empty.")
            return

        disc_val = self.inv_line_disc_var.get().strip() or "0"
        if self.inv_line_disc_mode_var.get() == "%":
            item = InvoiceLineInput(
                description=desc,
                quantity=self.inv_qty_var.get(),
                unit_price=self.inv_price_var.get(),
                discount_rate=disc_val,
                tax_exempt=self.inv_exempt_var.get(),
            )
        else:
            item = InvoiceLineInput(
                description=desc,
                quantity=self.inv_qty_var.get(),
                unit_price=self.inv_price_var.get(),
                discount_amount=disc_val,
                tax_exempt=self.inv_exempt_var.get(),
            )

        self._invoice_items.append(item)
        if not self._recalculate_invoice():
            self._invoice_items.pop()
            self._recalculate_invoice()

    def _remove_invoice_item(self) -> None:
        selected = self.inv_tree.selection()
        if not selected:
            return
        indices = sorted((int(item_id) for item_id in selected), reverse=True)
        for idx in indices:
            if 0 <= idx < len(self._invoice_items):
                self._invoice_items.pop(idx)
        self._recalculate_invoice()

    def _clear_invoice_items(self) -> None:
        self._invoice_items.clear()
        self._recalculate_invoice()

    def _recalculate_invoice(self) -> bool:
        self.inv_error_var.set("")
        try:
            calc = calculate_invoice(
                self._invoice_items,
                vat_rate=self.inv_vat_var.get(),
                tax_mode=TaxMode(self.inv_mode_var.get()),
                invoice_discount=self.inv_disc_var.get().strip() or "0",
                invoice_discount_type=DiscountType(self.inv_disc_type_var.get()),
            )
        except (NepaliPOSError, TypeError, ValueError) as exc:
            self.inv_error_var.set(str(exc))
            return False

        for row_id in self.inv_tree.get_children():
            self.inv_tree.delete(row_id)

        for idx, line in enumerate(calc.lines):
            total_disc = line.line_discount_amount + line.invoice_discount_share
            self.inv_tree.insert(
                "",
                tk.END,
                iid=str(idx),
                values=(
                    f"{line.description}{' (Exempt)' if line.tax_exempt else ''}",
                    str(line.quantity),
                    format_npr(line.unit_price, include_symbol=False),
                    format_npr(total_disc, include_symbol=False),
                    format_npr(line.taxable_amount, include_symbol=False),
                    format_npr(line.vat_amount, include_symbol=False),
                    format_npr(line.line_total, include_symbol=False),
                ),
            )

        self._last_invoice_calc = calc
        self.inv_summary_var.set(
            f"Gross: {format_npr(calc.gross_subtotal)}   |   "
            f"Line Disc: {format_npr(calc.line_discount_total)}   |   "
            f"Invoice Disc: {format_npr(calc.invoice_discount_total)}   |   "
            f"Taxable: {format_npr(calc.taxable_subtotal)}   |   "
            f"VAT ({calc.default_vat_rate}%): {format_npr(calc.vat_total)}"
        )
        self.inv_grand_total_var.set(f"Grand Total: {format_npr(calc.grand_total)}")
        self.inv_words_var.set(f"In Words: {npr_to_words(calc.grand_total, language='en')}")
        return True

    def _on_print_config_saved(self, config: DesktopPrintConfig) -> None:
        self._print_config = config

    def _open_print_preview(self) -> PrintPreviewDialog | None:
        if not self._recalculate_invoice() or self._last_invoice_calc is None:
            return None
        return PrintPreviewDialog(
            self,
            self._last_invoice_calc,
            self._print_config,
            config_path=self._config_path,
            on_config_saved=self._on_print_config_saved,
        )

    def _copy_invoice_summary(self) -> None:
        text = (
            f"{self.inv_summary_var.get()}\n"
            f"{self.inv_grand_total_var.get()}\n"
            f"{self.inv_words_var.get()}"
        )
        self._copy_to_clipboard(text, self.inv_error_var)

    # ------------------------------------------------------------------
    # Tab 4: Mobile Validator
    # ------------------------------------------------------------------
    def _build_phone_tab(self, parent: ttk.Frame) -> None:
        frame = ttk.LabelFrame(parent, text="Nepali Mobile Number Format Validator", padding=12)
        frame.pack(fill=tk.X)

        row = ttk.Frame(frame)
        row.pack(fill=tk.X)
        ttk.Label(row, text="Mobile Number:").pack(side=tk.LEFT, padx=(0, 8))
        self.phone_input_var = tk.StringVar(value="+977 984-1234567")
        ttk.Entry(row, textvariable=self.phone_input_var, width=28, font=FONT_DEVANAGARI).pack(
            side=tk.LEFT, padx=(0, 10)
        )
        ttk.Button(row, text="Validate", command=self._run_phone).pack(side=tk.LEFT)

        self.phone_status_var = tk.StringVar()
        self.phone_status_label = ttk.Label(frame, textvariable=self.phone_status_var)
        self.phone_status_label.pack(anchor=tk.W, pady=(10, 4))

        self.phone_details_var = tk.StringVar()
        ttk.Label(frame, textvariable=self.phone_details_var).pack(anchor=tk.W)

        ttk.Label(
            frame,
            text=(
                "Note: Format-only validation (10-digit 96/97/98 numbers, optional +977/977/00977, "
                "Devanagari digits supported). Does not verify active SIM registration."
            ),
            style="Muted.TLabel",
        ).pack(anchor=tk.W, pady=(10, 0))

        self._run_phone()

    def _run_phone(self) -> None:
        res = validate_nepali_mobile(self.phone_input_var.get())
        if res.is_valid:
            self.phone_status_label.configure(style="Success.TLabel")
            self.phone_status_var.set("VALID Nepali mobile format")
            carrier = res.carrier_hint or "Unknown / Other"
            self.phone_details_var.set(
                f"National: {res.normalized}   |   E.164: {res.e164}   |   Prefix Hint: {carrier}"
            )
        else:
            self.phone_status_label.configure(style="Error.TLabel")
            self.phone_status_var.set(f"INVALID: {res.reason}")
            self.phone_details_var.set("")

    # ------------------------------------------------------------------
    # Tab 5: Nepali Digits & Unicode
    # ------------------------------------------------------------------
    def _build_unicode_tab(self, parent: ttk.Frame) -> None:
        frame = ttk.LabelFrame(parent, text="Devanagari Digits & Unicode Helper", padding=12)
        frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(frame, text="Input Text:").pack(anchor=tk.W)
        self.uni_input = tk.Text(frame, height=5, font=FONT_DEVANAGARI, wrap=tk.WORD)
        self.uni_input.pack(fill=tk.X, pady=(4, 8))
        self.uni_input.insert("1.0", "Invoice #2083 - Rs. 1,25,000.00 / फोन: ९८४१२३४५६७")

        btns = ttk.Frame(frame)
        btns.pack(fill=tk.X, pady=(0, 8))
        ttk.Button(
            btns, text="To Nepali Digits (०-९)", command=lambda: self._run_unicode("to_ne")
        ).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(
            btns, text="To ASCII Digits (0-9)", command=lambda: self._run_unicode("to_ascii")
        ).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(
            btns, text="Normalize Devanagari (NFC)", command=lambda: self._run_unicode("nfc")
        ).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(btns, text="Copy Output", command=self._copy_unicode_output).pack(side=tk.RIGHT)

        ttk.Label(frame, text="Output:").pack(anchor=tk.W)
        self.uni_output = tk.Text(frame, height=5, font=FONT_DEVANAGARI, wrap=tk.WORD)
        self.uni_output.pack(fill=tk.BOTH, expand=True, pady=(4, 0))
        self._run_unicode("to_ne")

    def _run_unicode(self, action: str) -> None:
        text = self.uni_input.get("1.0", "end-1c")
        if action == "to_ne":
            result = to_nepali_digits(text)
        elif action == "to_ascii":
            result = to_ascii_digits(text)
        else:
            result = normalize_devanagari(text, collapse_whitespace=True)
        self.uni_output.delete("1.0", tk.END)
        self.uni_output.insert("1.0", result)

    def _copy_unicode_output(self) -> None:
        self._copy_to_clipboard(self.uni_output.get("1.0", "end-1c"))


def main() -> None:
    """Launch the NepaliPOS Toolkit desktop application."""
    _enable_dpi_awareness()
    app = NepaliPOSApp()
    app.mainloop()


if __name__ == "__main__":
    main()
