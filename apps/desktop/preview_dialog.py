"""Modal Print Preview Dialog for the NepaliPOS desktop Invoice Builder."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import TYPE_CHECKING, Literal

from apps.desktop.config import (
    FORMAT_ESCPOS,
    FORMAT_HTML_PDF,
    FORMAT_PLAIN_TEXT,
    SUPPORTED_FORMATS,
    DesktopPrintConfig,
    save_config,
)
from apps.desktop.printer import (
    NO_PRINTER_LABEL,
    PrinterError,
    discover_printers,
    export_html_to_pdf,
    open_html_in_browser,
    send_raw_to_printer,
)
from nepalipos.pos import (
    BillMetadata,
    EscPosOptions,
    InvoiceCalculation,
    ShopInfo,
    format_escpos_preview,
    increment_bill_number,
    render_escpos_receipt,
    render_html_invoice,
    render_text_receipt,
)

if TYPE_CHECKING:
    from collections.abc import Callable

PAPER_42_LABEL = "80mm (42 cols)"
PAPER_32_LABEL = "58mm (32 cols)"
HTML_A4_LABEL = "A4 Invoice"
HTML_80MM_LABEL = "80mm Receipt"


class PrintPreviewDialog(tk.Toplevel):
    """Modal dialog for printer selection, live receipt/invoice preview, and printing."""

    def __init__(
        self,
        parent: tk.Misc,
        calculation: InvoiceCalculation,
        config: DesktopPrintConfig,
        *,
        config_path: Path | None = None,
        on_bill_printed: Callable[[str], None] | None = None,
        on_config_saved: Callable[[DesktopPrintConfig], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self.title("Invoice Print Preview — NepaliPOS Toolkit")
        screen_h = self.winfo_screenheight()
        height = min(740, max(560, screen_h - 80))
        self.geometry(f"940x{height}")
        self.minsize(820, min(620, height))
        self.transient(parent if isinstance(parent, (tk.Tk, tk.Toplevel)) else None)
        self.grab_set()

        self._calculation = calculation
        self._config_path = config_path
        self._on_bill_printed = on_bill_printed
        self._on_config_saved = on_config_saved
        self._printer_backend = "unavailable"
        self._last_escpos_bytes: bytes = b""
        self._last_text: str = ""
        self._last_html: str = ""

        self._init_vars(config)
        self._build_ui()
        self._refresh_printers(preferred_printer=config.default_printer)
        self._bind_live_updates()
        self._on_format_changed()
        self._update_preview()

    def _init_vars(self, config: DesktopPrintConfig) -> None:
        self.printer_var = tk.StringVar(value=config.default_printer or NO_PRINTER_LABEL)
        self.format_var = tk.StringVar(value=config.preferred_format)
        self.paper_var = tk.StringVar(
            value=PAPER_32_LABEL if config.receipt_columns == 32 else PAPER_42_LABEL
        )
        self.html_layout_var = tk.StringVar(
            value=HTML_80MM_LABEL if config.html_layout == "80mm" else HTML_A4_LABEL
        )
        self.show_html_source_var = tk.BooleanVar(value=False)

        self.shop_name_var = tk.StringVar(value=config.shop_name)
        self.shop_address_var = tk.StringVar(value=config.shop_address)
        self.shop_phone_var = tk.StringVar(value=config.shop_phone)
        self.shop_pan_var = tk.StringVar(value=config.shop_pan_vat)
        self.footer_note_var = tk.StringVar(value=config.footer_note)

        self.bill_no_var = tk.StringVar(value=config.next_bill_number)
        self.customer_var = tk.StringVar(value="")
        self.cashier_var = tk.StringVar(value=config.cashier)
        self.auto_increment_var = tk.BooleanVar(value=config.auto_increment_bill)

        self.esc_double_header_var = tk.BooleanVar(value=config.escpos_double_height_header)
        self.esc_bold_total_var = tk.BooleanVar(value=config.escpos_bold_total)
        self.esc_cut_paper_var = tk.BooleanVar(value=config.escpos_cut_paper)
        self.esc_cash_drawer_var = tk.BooleanVar(value=config.escpos_open_cash_drawer)

        self.preview_info_var = tk.StringVar()
        self.status_var = tk.StringVar()

    def _build_ui(self) -> None:
        root = ttk.Frame(self, padding=12)
        root.pack(fill=tk.BOTH, expand=True)

        # 1. Printer & Format controls
        top_box = ttk.LabelFrame(root, text="Printer & Output Format", padding=10)
        top_box.pack(fill=tk.X, pady=(0, 8))
        top_box.columnconfigure(1, weight=1)

        ttk.Label(top_box, text="Select Printer:").grid(row=0, column=0, sticky=tk.W, padx=(0, 6))
        self.printer_combo = ttk.Combobox(
            top_box, textvariable=self.printer_var, state="readonly", width=36
        )
        self.printer_combo.grid(row=0, column=1, sticky=tk.EW, padx=(0, 8))
        ttk.Button(top_box, text="Refresh", command=self._refresh_printers).grid(
            row=0, column=2, padx=(0, 6)
        )
        ttk.Button(top_box, text="Save Defaults", command=self._save_defaults).grid(row=0, column=3)

        fmt_row = ttk.Frame(top_box)
        fmt_row.grid(row=1, column=0, columnspan=4, sticky=tk.EW, pady=(8, 0))

        ttk.Label(fmt_row, text="Format:").pack(side=tk.LEFT, padx=(0, 6))
        self.format_combo = ttk.Combobox(
            fmt_row,
            textvariable=self.format_var,
            values=SUPPORTED_FORMATS,
            state="readonly",
            width=28,
        )
        self.format_combo.pack(side=tk.LEFT, padx=(0, 14))

        ttk.Label(fmt_row, text="Paper / Layout:").pack(side=tk.LEFT, padx=(0, 6))
        self.paper_combo = ttk.Combobox(fmt_row, state="readonly", width=18)
        self.paper_combo.pack(side=tk.LEFT, padx=(0, 12))

        self.html_source_check = ttk.Checkbutton(
            fmt_row, text="Show HTML Source", variable=self.show_html_source_var
        )
        self.html_source_check.pack(side=tk.LEFT)

        # ESC/POS options sub-bar
        self.escpos_row = ttk.Frame(top_box)
        self.escpos_row.grid(row=2, column=0, columnspan=4, sticky=tk.W, pady=(8, 0))
        ttk.Checkbutton(
            self.escpos_row, text="Double-Height Header", variable=self.esc_double_header_var
        ).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Checkbutton(
            self.escpos_row, text="Bold Grand Total", variable=self.esc_bold_total_var
        ).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Checkbutton(
            self.escpos_row, text="Cut Paper (GS V)", variable=self.esc_cut_paper_var
        ).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Checkbutton(
            self.escpos_row, text="Open Cash Drawer (ESC p)", variable=self.esc_cash_drawer_var
        ).pack(side=tk.LEFT)

        # 2. Shop & Bill metadata
        meta_box = ttk.LabelFrame(root, text="Shop Header & Bill Details", padding=10)
        meta_box.pack(fill=tk.X, pady=(0, 8))
        for col in (1, 3, 5):
            meta_box.columnconfigure(col, weight=1)

        ttk.Label(meta_box, text="Shop Name:").grid(row=0, column=0, sticky=tk.W, padx=(0, 4))
        ttk.Entry(meta_box, textvariable=self.shop_name_var).grid(
            row=0, column=1, sticky=tk.EW, padx=(0, 10), pady=2
        )
        ttk.Label(meta_box, text="Address:").grid(row=0, column=2, sticky=tk.W, padx=(0, 4))
        ttk.Entry(meta_box, textvariable=self.shop_address_var).grid(
            row=0, column=3, sticky=tk.EW, padx=(0, 10), pady=2
        )
        ttk.Label(meta_box, text="Phone:").grid(row=0, column=4, sticky=tk.W, padx=(0, 4))
        ttk.Entry(meta_box, textvariable=self.shop_phone_var).grid(
            row=0, column=5, sticky=tk.EW, pady=2
        )

        ttk.Label(meta_box, text="PAN / VAT:").grid(row=1, column=0, sticky=tk.W, padx=(0, 4))
        ttk.Entry(meta_box, textvariable=self.shop_pan_var).grid(
            row=1, column=1, sticky=tk.EW, padx=(0, 10), pady=2
        )
        ttk.Label(meta_box, text="Bill No.:").grid(row=1, column=2, sticky=tk.W, padx=(0, 4))
        ttk.Entry(meta_box, textvariable=self.bill_no_var).grid(
            row=1, column=3, sticky=tk.EW, padx=(0, 10), pady=2
        )
        ttk.Label(meta_box, text="Customer:").grid(row=1, column=4, sticky=tk.W, padx=(0, 4))
        ttk.Entry(meta_box, textvariable=self.customer_var).grid(
            row=1, column=5, sticky=tk.EW, pady=2
        )

        ttk.Label(meta_box, text="Cashier:").grid(row=2, column=0, sticky=tk.W, padx=(0, 4))
        ttk.Entry(meta_box, textvariable=self.cashier_var).grid(
            row=2, column=1, sticky=tk.EW, padx=(0, 10), pady=2
        )
        ttk.Label(meta_box, text="Footer:").grid(row=2, column=2, sticky=tk.W, padx=(0, 4))
        ttk.Entry(meta_box, textvariable=self.footer_note_var).grid(
            row=2, column=3, sticky=tk.EW, padx=(0, 10), pady=2
        )
        ttk.Checkbutton(
            meta_box,
            text="Auto-increment Bill No. on Print",
            variable=self.auto_increment_var,
        ).grid(row=2, column=4, columnspan=2, sticky=tk.W, pady=2)

        # 3. Status & Action Bar. Packed to the BOTTOM before the preview so it always
        # keeps its space; the preview shrinks instead when the window is small or the
        # display is scaled (otherwise the buttons get pushed off-screen).
        actions = ttk.Frame(root)
        actions.pack(side=tk.BOTTOM, fill=tk.X)
        ttk.Button(actions, text="Print Now", command=self._print_now).pack(
            side=tk.LEFT, padx=(0, 8)
        )
        ttk.Button(actions, text="Open in Browser", command=self._open_in_browser).pack(
            side=tk.LEFT, padx=(0, 8)
        )
        ttk.Button(actions, text="Save As...", command=self._save_as).pack(side=tk.LEFT)
        ttk.Button(actions, text="Close", command=self.destroy).pack(side=tk.RIGHT)

        self.status_label = ttk.Label(root, textvariable=self.status_var, style="Muted.TLabel")
        self.status_label.pack(side=tk.BOTTOM, anchor=tk.W, pady=(6, 6))

        # 4. Live Preview Pane
        preview_box = ttk.LabelFrame(root, text="Live Preview", padding=8)
        preview_box.pack(fill=tk.BOTH, expand=True, pady=(0, 8))

        ttk.Label(preview_box, textvariable=self.preview_info_var, style="Muted.TLabel").pack(
            anchor=tk.W, pady=(0, 4)
        )

        text_wrap = ttk.Frame(preview_box)
        text_wrap.pack(fill=tk.BOTH, expand=True)
        self.preview_text = tk.Text(
            text_wrap,
            font=("Consolas", 10),
            height=12,
            wrap=tk.NONE,
            background="#fcfcfc",
            foreground="#111827",
            padx=10,
            pady=8,
        )
        y_scroll = ttk.Scrollbar(text_wrap, orient=tk.VERTICAL, command=self.preview_text.yview)
        x_scroll = ttk.Scrollbar(text_wrap, orient=tk.HORIZONTAL, command=self.preview_text.xview)
        self.preview_text.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)
        self.preview_text.grid(row=0, column=0, sticky=tk.NSEW)
        y_scroll.grid(row=0, column=1, sticky=tk.NS)
        x_scroll.grid(row=1, column=0, sticky=tk.EW)
        text_wrap.rowconfigure(0, weight=1)
        text_wrap.columnconfigure(0, weight=1)

    def _bind_live_updates(self) -> None:
        self.format_var.trace_add("write", lambda *_: self._on_format_changed())
        for var in (
            self.paper_var,
            self.html_layout_var,
            self.show_html_source_var,
            self.shop_name_var,
            self.shop_address_var,
            self.shop_phone_var,
            self.shop_pan_var,
            self.footer_note_var,
            self.bill_no_var,
            self.customer_var,
            self.cashier_var,
            self.esc_double_header_var,
            self.esc_bold_total_var,
            self.esc_cut_paper_var,
            self.esc_cash_drawer_var,
        ):
            var.trace_add("write", lambda *_: self._update_preview())

    def _refresh_printers(self, *, preferred_printer: str | None = None) -> None:
        discovery = discover_printers()
        self._printer_backend = discovery.backend
        options = list(discovery.printers)
        if not options:
            options = [NO_PRINTER_LABEL]
        self.printer_combo.configure(values=options)

        current = preferred_printer if preferred_printer is not None else self.printer_var.get()
        if current and current in options:
            self.printer_var.set(current)
        elif discovery.default_printer and discovery.default_printer in options:
            self.printer_var.set(discovery.default_printer)
        else:
            self.printer_var.set(options[0])

        if discovery.printers:
            self._set_status(
                f"Detected {len(discovery.printers)} printer(s) via {discovery.backend}.",
                kind="muted",
            )
        else:
            self._set_status(
                "No system printers detected; you can still preview, open in browser, or Save As.",
                kind="muted",
            )

    def _on_format_changed(self) -> None:
        fmt = self.format_var.get()
        if fmt == FORMAT_HTML_PDF:
            self.paper_combo.configure(
                values=(HTML_A4_LABEL, HTML_80MM_LABEL),
                textvariable=self.html_layout_var,
            )
            self.html_source_check.state(["!disabled"])
            self.escpos_row.grid_remove()
        else:
            self.paper_combo.configure(
                values=(PAPER_42_LABEL, PAPER_32_LABEL),
                textvariable=self.paper_var,
            )
            self.html_source_check.state(["disabled"])
            if fmt == FORMAT_ESCPOS:
                self.escpos_row.grid()
            else:
                self.escpos_row.grid_remove()
        self._update_preview()

    def _current_shop(self) -> ShopInfo:
        return ShopInfo(
            name=self.shop_name_var.get().strip() or "NepaliPOS Store",
            address=self.shop_address_var.get().strip(),
            phone=self.shop_phone_var.get().strip(),
            pan_vat=self.shop_pan_var.get().strip(),
            footer_note=self.footer_note_var.get().strip(),
        )

    def _current_bill(self) -> BillMetadata:
        return BillMetadata(
            bill_number=self.bill_no_var.get().strip() or "INV-0001",
            customer_name=self.customer_var.get().strip(),
            cashier=self.cashier_var.get().strip(),
        )

    def _receipt_columns(self) -> int:
        return 32 if self.paper_var.get() == PAPER_32_LABEL else 42

    def _html_layout(self) -> Literal["80mm", "a4"]:
        return "80mm" if self.html_layout_var.get() == HTML_80MM_LABEL else "a4"

    def _escpos_options(self) -> EscPosOptions:
        return EscPosOptions(
            columns=self._receipt_columns(),
            double_height_header=self.esc_double_header_var.get(),
            bold_total=self.esc_bold_total_var.get(),
            cut_paper=self.esc_cut_paper_var.get(),
            open_cash_drawer=self.esc_cash_drawer_var.get(),
        )

    def _build_config_snapshot(self) -> DesktopPrintConfig:
        selected_printer = self.printer_var.get()
        return DesktopPrintConfig(
            default_printer="" if selected_printer == NO_PRINTER_LABEL else selected_printer,
            preferred_format=self.format_var.get(),
            receipt_columns=self._receipt_columns(),
            html_layout=self._html_layout(),
            shop_name=self.shop_name_var.get().strip() or "NepaliPOS Store",
            shop_address=self.shop_address_var.get().strip(),
            shop_phone=self.shop_phone_var.get().strip(),
            shop_pan_vat=self.shop_pan_var.get().strip(),
            footer_note=self.footer_note_var.get().strip(),
            cashier=self.cashier_var.get().strip(),
            next_bill_number=self.bill_no_var.get().strip() or "INV-0001",
            auto_increment_bill=self.auto_increment_var.get(),
            escpos_double_height_header=self.esc_double_header_var.get(),
            escpos_bold_total=self.esc_bold_total_var.get(),
            escpos_cut_paper=self.esc_cut_paper_var.get(),
            escpos_open_cash_drawer=self.esc_cash_drawer_var.get(),
        )

    def _update_preview(self) -> None:
        shop = self._current_shop()
        bill = self._current_bill()
        fmt = self.format_var.get()
        cols = self._receipt_columns()

        self._last_text = render_text_receipt(
            self._calculation,
            shop=shop,
            bill=bill,
            columns=cols,
        )
        self._last_html = render_html_invoice(
            self._calculation,
            shop=shop,
            bill=bill,
            layout=self._html_layout(),
        )

        if fmt == FORMAT_ESCPOS:
            opts = self._escpos_options()
            self._last_escpos_bytes = render_escpos_receipt(
                self._calculation,
                shop=shop,
                bill=bill,
                options=opts,
            )
            hex_head = " ".join(f"{b:02X}" for b in self._last_escpos_bytes[:16])
            self.preview_info_var.set(
                f"ESC/POS Raw Payload: {len(self._last_escpos_bytes)} bytes | "
                f"Width: {cols} cols | Header Hex: {hex_head} ..."
            )
            display_content = format_escpos_preview(self._last_escpos_bytes, encoding=opts.encoding)
        elif fmt == FORMAT_HTML_PDF:
            layout = self._html_layout()
            if self.show_html_source_var.get():
                self.preview_info_var.set(
                    f"HTML Invoice Source ({layout.upper()}) — use 'Open in Browser' or "
                    "'Save As...' for rendered HTML / PDF."
                )
                display_content = self._last_html
            else:
                self.preview_info_var.set(
                    f"HTML / PDF Invoice ({layout.upper()}) Preview — click 'Open in Browser' "
                    "for full styled view or 'Save As...' for .html / .pdf."
                )
                display_content = render_text_receipt(
                    self._calculation,
                    shop=shop,
                    bill=bill,
                    columns=56 if layout == "a4" else 42,
                )
        else:
            self.preview_info_var.set(f"Plain-Text Receipt ({cols} columns)")
            display_content = self._last_text

        self.preview_text.configure(state=tk.NORMAL)
        self.preview_text.delete("1.0", tk.END)
        self.preview_text.insert("1.0", display_content)
        self.preview_text.configure(state=tk.DISABLED)

    def _set_status(self, message: str, *, kind: Literal["muted", "success", "error"]) -> None:
        style_map = {
            "muted": "Muted.TLabel",
            "success": "Success.TLabel",
            "error": "Error.TLabel",
        }
        self.status_label.configure(style=style_map[kind])
        self.status_var.set(message)

    def _persist_config(self) -> Path | None:
        """Save the current dialog settings; report (not raise) disk errors."""
        cfg = self._build_config_snapshot()
        try:
            saved_path = save_config(cfg, self._config_path)
        except OSError as exc:
            self._set_status(f"Could not save settings: {exc}", kind="error")
            return None
        if self._on_config_saved is not None:
            self._on_config_saved(cfg)
        return saved_path

    def _save_defaults(self) -> None:
        saved_path = self._persist_config()
        if saved_path is not None:
            self._set_status(f"Saved printer & shop defaults to {saved_path}", kind="success")

    def _advance_bill_number_if_enabled(self) -> str:
        """Advance the bill number after a print. Returns a status suffix for the user."""
        if not self.auto_increment_var.get():
            return ""
        next_bill = increment_bill_number(self.bill_no_var.get())
        self.bill_no_var.set(next_bill)
        if self._persist_config() is None:
            return f" Next bill: {next_bill} (not saved to disk)."
        if self._on_bill_printed is not None:
            self._on_bill_printed(next_bill)
        return f" Next bill: {next_bill}."

    def _print_now(self) -> None:
        fmt = self.format_var.get()
        printer_name = self.printer_var.get()
        bill_no = self._current_bill().bill_number

        if not self._calculation.lines and not messagebox.askyesno(
            "Empty Invoice",
            "This invoice has no line items. Print it anyway?",
            parent=self,
        ):
            return

        try:
            if fmt == FORMAT_ESCPOS:
                msg = send_raw_to_printer(
                    printer_name,
                    self._last_escpos_bytes,
                    job_name=f"NepaliPOS {bill_no}",
                    datatype="RAW",
                )
            elif fmt == FORMAT_PLAIN_TEXT:
                payload = self._last_text.replace("\n", "\r\n").encode("utf-8", errors="replace")
                msg = send_raw_to_printer(
                    printer_name,
                    payload,
                    job_name=f"NepaliPOS {bill_no}",
                    datatype="RAW",
                )
            else:
                html_auto = render_html_invoice(
                    self._calculation,
                    shop=self._current_shop(),
                    bill=self._current_bill(),
                    layout=self._html_layout(),
                    auto_print=True,
                )
                temp_path = open_html_in_browser(html_auto)
                msg = f"Opened HTML invoice in browser for printing ({temp_path.name})."
        except (PrinterError, OSError) as exc:
            # OSError covers ctypes/winspool load failures and temp-file write errors.
            self._set_status(str(exc), kind="error")
            messagebox.showerror("Print Failed", str(exc), parent=self)
            return

        suffix = self._advance_bill_number_if_enabled()
        self._set_status(msg + suffix, kind="success")

    def _open_in_browser(self) -> None:
        try:
            temp_path = open_html_in_browser(self._last_html)
        except (PrinterError, OSError) as exc:
            self._set_status(str(exc), kind="error")
            messagebox.showerror("Browser Open Failed", str(exc), parent=self)
            return
        self._set_status(f"Opened invoice preview in browser ({temp_path.name}).", kind="success")

    def _save_as(self) -> None:
        fmt = self.format_var.get()
        bill_slug = (self.bill_no_var.get().strip() or "invoice").replace(" ", "_")

        if fmt == FORMAT_ESCPOS:
            filetypes = [("ESC/POS Binary", "*.bin *.escpos"), ("All Files", "*.*")]
            default_ext = ".bin"
            initial_file = f"{bill_slug}.bin"
        elif fmt == FORMAT_HTML_PDF:
            filetypes = [
                ("HTML Invoice", "*.html"),
                ("PDF Document", "*.pdf"),
                ("All Files", "*.*"),
            ]
            default_ext = ".html"
            initial_file = f"{bill_slug}.html"
        else:
            filetypes = [("Plain Text Receipt", "*.txt"), ("All Files", "*.*")]
            default_ext = ".txt"
            initial_file = f"{bill_slug}.txt"

        chosen = filedialog.asksaveasfilename(
            parent=self,
            title="Save Receipt / Invoice",
            defaultextension=default_ext,
            initialfile=initial_file,
            filetypes=filetypes,
        )
        if not chosen:
            return

        target = Path(chosen)
        try:
            if target.suffix.lower() == ".pdf":
                export_html_to_pdf(self._last_html, target)
            elif fmt == FORMAT_ESCPOS and target.suffix.lower() in (".bin", ".escpos"):
                target.write_bytes(self._last_escpos_bytes)
            elif fmt == FORMAT_HTML_PDF or target.suffix.lower() in (".html", ".htm"):
                target.write_text(self._last_html, encoding="utf-8")
            else:
                target.write_text(self._last_text, encoding="utf-8")
        except (OSError, PrinterError) as exc:
            self._set_status(str(exc), kind="error")
            messagebox.showerror("Save Failed", str(exc), parent=self)
            return

        self._set_status(f"Saved invoice to {target}", kind="success")
