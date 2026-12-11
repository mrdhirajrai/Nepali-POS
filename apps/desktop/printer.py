"""System printer discovery, raw ESC/POS & text printing, and HTML/PDF export."""

from __future__ import annotations

import contextlib
import ctypes
import importlib
import os
import shutil
import subprocess
import sys
import tempfile
import webbrowser
from dataclasses import dataclass
from pathlib import Path
from typing import Any

NO_PRINTER_LABEL = "(No printer / Save or Browser only)"


class PrinterError(RuntimeError):
    """Raised when printer discovery, raw spooling, or PDF export fails."""


@dataclass(frozen=True, slots=True)
class PrinterDiscovery:
    """Detected local/network printers and active discovery backend."""

    printers: tuple[str, ...]
    default_printer: str
    backend: str


def _import_win32print() -> Any | None:
    if sys.platform != "win32":
        return None
    try:
        return importlib.import_module("win32print")
    except ImportError:
        return None


def _discover_via_winspool() -> PrinterDiscovery:
    import ctypes.wintypes as wt

    class _PrinterInfo4W(ctypes.Structure):
        _fields_ = [
            ("pPrinterName", wt.LPWSTR),
            ("pServerName", wt.LPWSTR),
            ("Attributes", wt.DWORD),
        ]

    winspool = ctypes.WinDLL("winspool.drv", use_last_error=True)
    flags = 2 | 4  # PRINTER_ENUM_LOCAL | PRINTER_ENUM_CONNECTIONS
    needed = wt.DWORD(0)
    count = wt.DWORD(0)
    winspool.EnumPrintersW(flags, None, 4, None, 0, ctypes.byref(needed), ctypes.byref(count))

    printers: list[str] = []
    if needed.value > 0:
        buf = ctypes.create_string_buffer(needed.value)
        ok = winspool.EnumPrintersW(
            flags, None, 4, buf, needed.value, ctypes.byref(needed), ctypes.byref(count)
        )
        if ok and count.value > 0:
            arr = (_PrinterInfo4W * count.value).from_buffer(buf)
            for info in arr:
                if info.pPrinterName:
                    printers.append(str(info.pPrinterName))

    default_name = ""
    size = wt.DWORD(260)
    default_buf = ctypes.create_unicode_buffer(size.value)
    if winspool.GetDefaultPrinterW(default_buf, ctypes.byref(size)):
        default_name = default_buf.value

    return PrinterDiscovery(
        printers=tuple(dict.fromkeys(printers)),
        default_printer=default_name,
        backend="winspool",
    )


def discover_printers() -> PrinterDiscovery:
    """Detect installed system printers using ``win32print`` or Windows ``winspool.drv``."""
    win32print = _import_win32print()
    if win32print is not None:
        try:
            flags = win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
            raw_printers = win32print.EnumPrinters(flags, None, 2)
            names = [
                str(entry["pPrinterName"])
                for entry in raw_printers
                if isinstance(entry, dict) and entry.get("pPrinterName")
            ]
            default_name = ""
            try:
                default_name = str(win32print.GetDefaultPrinter() or "")
            except Exception:
                default_name = ""
            return PrinterDiscovery(
                printers=tuple(dict.fromkeys(names)),
                default_printer=default_name,
                backend="win32print",
            )
        except Exception:
            pass

    if sys.platform == "win32":
        try:
            return _discover_via_winspool()
        except Exception:
            pass

    return PrinterDiscovery(printers=(), default_printer="", backend="unavailable")


def _send_raw_via_win32print(
    win32print: Any,
    printer_name: str,
    payload: bytes,
    *,
    job_name: str,
    datatype: str,
) -> str:
    handle = win32print.OpenPrinter(printer_name)
    try:
        win32print.StartDocPrinter(handle, 1, (job_name, None, datatype))
        try:
            win32print.StartPagePrinter(handle)
            try:
                written = win32print.WritePrinter(handle, payload)
            finally:
                win32print.EndPagePrinter(handle)
        finally:
            win32print.EndDocPrinter(handle)
    finally:
        win32print.ClosePrinter(handle)
    return f"Sent {written} bytes to '{printer_name}' ({datatype}, win32print)."


def _send_raw_via_winspool(
    printer_name: str,
    payload: bytes,
    *,
    job_name: str,
    datatype: str,
) -> str:
    import ctypes.wintypes as wt

    class _DocInfo1W(ctypes.Structure):
        _fields_ = [
            ("pDocName", wt.LPWSTR),
            ("pOutputFile", wt.LPWSTR),
            ("pDatatype", wt.LPWSTR),
        ]

    winspool = ctypes.WinDLL("winspool.drv", use_last_error=True)
    winspool.OpenPrinterW.argtypes = [wt.LPWSTR, ctypes.POINTER(wt.HANDLE), ctypes.c_void_p]
    winspool.OpenPrinterW.restype = wt.BOOL
    winspool.StartDocPrinterW.argtypes = [wt.HANDLE, wt.DWORD, ctypes.POINTER(_DocInfo1W)]
    winspool.StartDocPrinterW.restype = wt.DWORD
    winspool.StartPagePrinter.argtypes = [wt.HANDLE]
    winspool.StartPagePrinter.restype = wt.BOOL
    winspool.WritePrinter.argtypes = [
        wt.HANDLE,
        ctypes.c_void_p,
        wt.DWORD,
        ctypes.POINTER(wt.DWORD),
    ]
    winspool.WritePrinter.restype = wt.BOOL
    winspool.EndPagePrinter.argtypes = [wt.HANDLE]
    winspool.EndPagePrinter.restype = wt.BOOL
    winspool.EndDocPrinter.argtypes = [wt.HANDLE]
    winspool.EndDocPrinter.restype = wt.BOOL
    winspool.ClosePrinter.argtypes = [wt.HANDLE]
    winspool.ClosePrinter.restype = wt.BOOL

    handle = wt.HANDLE()
    if not winspool.OpenPrinterW(printer_name, ctypes.byref(handle), None):
        err = ctypes.get_last_error()
        raise PrinterError(f"Could not open printer '{printer_name}': {ctypes.FormatError(err)}")

    doc_info = _DocInfo1W(pDocName=job_name, pOutputFile=None, pDatatype=datatype)
    written = wt.DWORD(0)
    try:
        job_id = winspool.StartDocPrinterW(handle, 1, ctypes.byref(doc_info))
        if job_id == 0:
            err = ctypes.get_last_error()
            raise PrinterError(
                f"Failed to start print job on '{printer_name}': {ctypes.FormatError(err)}"
            )
        try:
            if not winspool.StartPagePrinter(handle):
                err = ctypes.get_last_error()
                raise PrinterError(
                    f"Failed to start page on '{printer_name}': {ctypes.FormatError(err)}"
                )
            try:
                raw_buf = ctypes.create_string_buffer(payload, len(payload))
                if not winspool.WritePrinter(handle, raw_buf, len(payload), ctypes.byref(written)):
                    err = ctypes.get_last_error()
                    raise PrinterError(
                        f"Failed writing to printer '{printer_name}': {ctypes.FormatError(err)}"
                    )
            finally:
                winspool.EndPagePrinter(handle)
        finally:
            winspool.EndDocPrinter(handle)
    finally:
        winspool.ClosePrinter(handle)

    return f"Sent {written.value} bytes to '{printer_name}' ({datatype}, winspool)."


def send_raw_to_printer(
    printer_name: str,
    payload: bytes,
    *,
    job_name: str = "NepaliPOS Receipt",
    datatype: str = "RAW",
) -> str:
    """Send raw ESC/POS bytes or plain text to a selected Windows printer."""
    cleaned = printer_name.strip()
    if not cleaned or cleaned == NO_PRINTER_LABEL:
        raise PrinterError("No printer selected. Choose a system printer or use Save As / Browser.")

    if not payload:
        raise PrinterError("Print payload is empty.")

    win32print = _import_win32print()
    if win32print is not None:
        try:
            return _send_raw_via_win32print(
                win32print,
                cleaned,
                payload,
                job_name=job_name,
                datatype=datatype,
            )
        except Exception as exc:
            raise PrinterError(f"Printing failed via win32print: {exc}") from exc

    if sys.platform == "win32":
        return _send_raw_via_winspool(
            cleaned,
            payload,
            job_name=job_name,
            datatype=datatype,
        )

    raise PrinterError(
        "Direct raw printing requires Windows (win32print / winspool). "
        "Use 'Save As...' or 'Open in Browser' instead."
    )


def open_html_in_browser(html_content: str, *, prefix: str = "nepalipos_invoice_") -> Path:
    """Write HTML invoice content to a temporary file and open it in the default browser."""
    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        suffix=".html",
        prefix=prefix,
        delete=False,
    ) as tmp:
        tmp.write(html_content)
        temp_path = Path(tmp.name)

    opened = webbrowser.open(temp_path.resolve().as_uri())
    if not opened:
        raise PrinterError(f"Saved HTML to '{temp_path}', but could not open a web browser.")
    return temp_path


def _find_chromium_executable() -> Path | None:
    for candidate in ("msedge", "msedge.exe", "chrome", "chrome.exe", "chromium"):
        found = shutil.which(candidate)
        if found:
            return Path(found)

    if sys.platform == "win32":
        program_files = [
            os.environ.get("PROGRAMFILES", ""),
            os.environ.get("PROGRAMFILES(X86)", ""),
            os.environ.get("LOCALAPPDATA", ""),
        ]
        rel_paths = (
            Path("Microsoft") / "Edge" / "Application" / "msedge.exe",
            Path("Google") / "Chrome" / "Application" / "chrome.exe",
        )
        for root in program_files:
            if not root:
                continue
            for rel in rel_paths:
                candidate_path = Path(root) / rel
                if candidate_path.is_file():
                    return candidate_path
    return None


def export_html_to_pdf(html_content: str, output_path: Path) -> Path:
    """Export an HTML invoice to PDF using headless Microsoft Edge or Google Chrome."""
    browser_exe = _find_chromium_executable()
    if browser_exe is None:
        raise PrinterError(
            "Direct PDF export requires Microsoft Edge or Google Chrome. "
            "Use 'Open in Browser' and select 'Save as PDF' in the print dialog."
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        suffix=".html",
        prefix="nepalipos_pdf_",
        delete=False,
    ) as tmp:
        tmp.write(html_content)
        html_path = Path(tmp.name)

    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
    try:
        proc = subprocess.run(
            [
                str(browser_exe),
                "--headless",
                "--disable-gpu",
                "--no-pdf-header-footer",
                f"--print-to-pdf={output_path.resolve()}",
                html_path.resolve().as_uri(),
            ],
            capture_output=True,
            text=True,
            timeout=20,
            creationflags=creationflags,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise PrinterError(f"Failed to run browser PDF export: {exc}") from exc
    finally:
        with contextlib.suppress(OSError):
            html_path.unlink(missing_ok=True)

    if proc.returncode != 0 or not output_path.is_file() or output_path.stat().st_size == 0:
        detail = proc.stderr.strip() or proc.stdout.strip() or f"exit code {proc.returncode}"
        raise PrinterError(f"PDF export failed ({detail}). Try 'Open in Browser' -> Print -> PDF.")
    return output_path
