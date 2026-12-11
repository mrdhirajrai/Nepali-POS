from __future__ import annotations

import sys
import tkinter as tk
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from apps.desktop import printer as printer_mod  # noqa: E402
from apps.desktop.app import NepaliPOSApp  # noqa: E402
from apps.desktop.config import (  # noqa: E402
    FORMAT_ESCPOS,
    FORMAT_HTML_PDF,
    FORMAT_PLAIN_TEXT,
    DesktopPrintConfig,
    load_config,
    save_config,
)
from apps.desktop.preview_dialog import PAPER_32_LABEL  # noqa: E402


class TestDesktopConfig:
    def test_save_and_load_roundtrip(self, tmp_path: Path) -> None:
        cfg_file = tmp_path / "nested" / "desktop_config.json"
        cfg = DesktopPrintConfig(
            default_printer="POS-80",
            preferred_format=FORMAT_ESCPOS,
            receipt_columns=32,
            html_layout="80mm",
            shop_name="Everest Traders",
            shop_pan_vat="600999888",
            next_bill_number="INV-0077",
            escpos_open_cash_drawer=True,
        )
        save_config(cfg, cfg_file)
        loaded = load_config(cfg_file)
        assert loaded == cfg

    def test_load_missing_or_corrupt_config_returns_defaults(self, tmp_path: Path) -> None:
        missing = tmp_path / "does_not_exist.json"
        assert load_config(missing) == DesktopPrintConfig()

        corrupt = tmp_path / "bad.json"
        corrupt.write_text("{not valid json", encoding="utf-8")
        assert load_config(corrupt) == DesktopPrintConfig()

        wrong_values = tmp_path / "invalid_fields.json"
        wrong_values.write_text(
            '{"preferred_format": "PDF-ONLY", "receipt_columns": 99, "html_layout": "A5"}',
            encoding="utf-8",
        )
        loaded = load_config(wrong_values)
        assert loaded.preferred_format == FORMAT_PLAIN_TEXT
        assert loaded.receipt_columns == 42
        assert loaded.html_layout == "a4"


class TestPrinterModule:
    def test_discover_printers_safe(self) -> None:
        discovery = printer_mod.discover_printers()
        assert isinstance(discovery.printers, tuple)
        assert discovery.backend in ("win32print", "winspool", "unavailable")

    def test_discover_and_send_with_mocked_win32print(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        calls: list[Any] = []

        def enum_printers(flags: int, name: str | None, level: int) -> list[dict[str, str]]:
            return [{"pPrinterName": "Thermal-80"}, {"pPrinterName": "Office-Laser"}]

        def get_default_printer() -> str:
            return "Thermal-80"

        def open_printer(name: str) -> str:
            calls.append(("open", name))
            return "HANDLE"

        def start_doc_printer(handle: str, level: int, info: tuple[str, None, str]) -> int:
            calls.append(("start_doc", info))
            return 1

        def start_page_printer(handle: str) -> None:
            calls.append(("start_page", handle))

        def write_printer(handle: str, payload: bytes) -> int:
            calls.append(("write", payload))
            return len(payload)

        def end_page_printer(handle: str) -> None:
            calls.append(("end_page", handle))

        def end_doc_printer(handle: str) -> None:
            calls.append(("end_doc", handle))

        def close_printer(handle: str) -> None:
            calls.append(("close", handle))

        fake_win32print = SimpleNamespace(
            PRINTER_ENUM_LOCAL=2,
            PRINTER_ENUM_CONNECTIONS=4,
            EnumPrinters=enum_printers,
            GetDefaultPrinter=get_default_printer,
            OpenPrinter=open_printer,
            StartDocPrinter=start_doc_printer,
            StartPagePrinter=start_page_printer,
            WritePrinter=write_printer,
            EndPagePrinter=end_page_printer,
            EndDocPrinter=end_doc_printer,
            ClosePrinter=close_printer,
        )

        monkeypatch.setattr(printer_mod, "_import_win32print", lambda: fake_win32print)
        disc = printer_mod.discover_printers()
        assert disc.printers == ("Thermal-80", "Office-Laser")
        assert disc.default_printer == "Thermal-80"
        assert disc.backend == "win32print"

        msg = printer_mod.send_raw_to_printer("Thermal-80", b"\x1b@Hello")
        assert "Thermal-80" in msg
        assert ("write", b"\x1b@Hello") in calls

    def test_send_raw_validation_and_pdf_fallback_error(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        with pytest.raises(printer_mod.PrinterError):
            printer_mod.send_raw_to_printer("", b"data")
        with pytest.raises(printer_mod.PrinterError):
            printer_mod.send_raw_to_printer(printer_mod.NO_PRINTER_LABEL, b"data")
        with pytest.raises(printer_mod.PrinterError):
            printer_mod.send_raw_to_printer("SomePrinter", b"")

        monkeypatch.setattr(printer_mod, "_find_chromium_executable", lambda: None)
        with pytest.raises(printer_mod.PrinterError):
            printer_mod.export_html_to_pdf("<html></html>", tmp_path / "out.pdf")

    def test_open_html_in_browser(self, monkeypatch: pytest.MonkeyPatch) -> None:
        opened_urls: list[str] = []

        def fake_open(url: str) -> bool:
            opened_urls.append(url)
            return True

        monkeypatch.setattr(printer_mod.webbrowser, "open", fake_open)
        path = printer_mod.open_html_in_browser("<html><body>Bill</body></html>")
        try:
            assert path.is_file()
            assert opened_urls and opened_urls[0].startswith("file:///")
        finally:
            path.unlink(missing_ok=True)


class TestPrintPreviewDialog:
    def test_preview_dialog_formats_and_print_flow(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        cfg_path = tmp_path / "cfg.json"
        try:
            app = NepaliPOSApp(config_path=cfg_path)
        except tk.TclError as exc:
            pytest.skip(f"No GUI display available: {exc}")

        monkeypatch.setattr(
            "apps.desktop.preview_dialog.discover_printers",
            lambda: SimpleNamespace(
                printers=("Mock-Thermal-80",),
                default_printer="Mock-Thermal-80",
                backend="win32print",
            ),
        )
        sent_jobs: list[tuple[str, bytes]] = []

        def fake_send(
            printer_name: str,
            payload: bytes,
            *,
            job_name: str = "NepaliPOS Receipt",
            datatype: str = "RAW",
        ) -> str:
            sent_jobs.append((printer_name, payload))
            return f"Sent {len(payload)} bytes to '{printer_name}'."

        monkeypatch.setattr("apps.desktop.preview_dialog.send_raw_to_printer", fake_send)

        try:
            dialog = app._open_print_preview()
            assert dialog is not None
            dialog.update_idletasks()

            # Default plain-text preview
            plain_preview = dialog.preview_text.get("1.0", "end-1c")
            assert "Masala Tea" in plain_preview
            assert "GRAND TOTAL" in plain_preview

            # Switch to 32-column thermal ESC/POS
            dialog.format_var.set(FORMAT_ESCPOS)
            dialog.paper_var.set(PAPER_32_LABEL)
            dialog.esc_cash_drawer_var.set(True)
            dialog.update_idletasks()
            esc_preview = dialog.preview_text.get("1.0", "end-1c")
            assert "[ESC @ INIT]" in esc_preview
            assert "[ESC p OPEN CASH DRAWER]" in esc_preview

            # Save defaults
            dialog.shop_name_var.set("Yak Cafe")
            dialog._save_defaults()
            saved = load_config(cfg_path)
            assert saved.shop_name == "Yak Cafe"
            assert saved.default_printer == "Mock-Thermal-80"

            # Print Now -> sends ESC/POS bytes and auto-increments INV-0001 -> INV-0002
            dialog._print_now()
            assert len(sent_jobs) == 1
            assert sent_jobs[0][0] == "Mock-Thermal-80"
            assert b"Yak Cafe" in sent_jobs[0][1]
            assert dialog.bill_no_var.get() == "INV-0002"

            # Switch to HTML/PDF + toggle HTML source
            dialog.format_var.set(FORMAT_HTML_PDF)
            dialog.show_html_source_var.set(True)
            dialog.update_idletasks()
            html_preview = dialog.preview_text.get("1.0", "end-1c")
            assert "<!DOCTYPE html>" in html_preview

            # A config write failure after a successful print is reported, not raised
            def failing_save(*_args: Any, **_kwargs: Any) -> Path:
                raise OSError("disk full")

            monkeypatch.setattr("apps.desktop.preview_dialog.save_config", failing_save)
            dialog.format_var.set(FORMAT_PLAIN_TEXT)
            dialog._print_now()
            assert len(sent_jobs) == 2
            assert dialog.bill_no_var.get() == "INV-0003"
            assert "not saved" in dialog.status_var.get()

            dialog.destroy()
        finally:
            app.destroy()


class TestPrintPreviewEdgeCases:
    def test_empty_invoice_print_requires_confirmation(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        try:
            app = NepaliPOSApp(config_path=tmp_path / "cfg.json")
        except tk.TclError as exc:
            pytest.skip(f"No GUI display available: {exc}")

        monkeypatch.setattr(
            "apps.desktop.preview_dialog.discover_printers",
            lambda: SimpleNamespace(printers=("P1",), default_printer="P1", backend="winspool"),
        )
        sent: list[bytes] = []
        monkeypatch.setattr(
            "apps.desktop.preview_dialog.send_raw_to_printer",
            lambda name, payload, **_: sent.append(payload) or "ok",
        )
        answers = iter([False, True])
        monkeypatch.setattr(
            "apps.desktop.preview_dialog.messagebox.askyesno", lambda *a, **k: next(answers)
        )

        try:
            app._clear_invoice_items()
            dialog = app._open_print_preview()
            assert dialog is not None
            assert "(No items)" in dialog.preview_text.get("1.0", "end-1c")

            dialog._print_now()  # user declines
            assert sent == []
            assert dialog.bill_no_var.get() == "INV-0001"

            dialog._print_now()  # user confirms
            assert len(sent) == 1
            assert dialog.bill_no_var.get() == "INV-0002"
            dialog.destroy()
        finally:
            app.destroy()

    def test_os_error_during_print_is_reported(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        try:
            app = NepaliPOSApp(config_path=tmp_path / "cfg.json")
        except tk.TclError as exc:
            pytest.skip(f"No GUI display available: {exc}")

        monkeypatch.setattr(
            "apps.desktop.preview_dialog.discover_printers",
            lambda: SimpleNamespace(printers=("P1",), default_printer="P1", backend="winspool"),
        )

        def broken_send(*_a: Any, **_k: Any) -> str:
            raise OSError("winspool.drv could not be loaded")

        errors: list[str] = []
        monkeypatch.setattr("apps.desktop.preview_dialog.send_raw_to_printer", broken_send)
        monkeypatch.setattr(
            "apps.desktop.preview_dialog.messagebox.showerror",
            lambda title, msg, **_: errors.append(msg),
        )

        try:
            dialog = app._open_print_preview()
            assert dialog is not None
            dialog._print_now()
            assert errors and "winspool" in errors[0]
            assert dialog.bill_no_var.get() == "INV-0001"  # not advanced on failure
            dialog.destroy()
        finally:
            app.destroy()
