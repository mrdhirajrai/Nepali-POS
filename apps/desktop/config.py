"""Persistent JSON configuration for the NepaliPOS desktop application."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

FORMAT_PLAIN_TEXT = "Plain-Text Receipt"
FORMAT_ESCPOS = "Thermal ESC/POS (Direct Raw)"
FORMAT_HTML_PDF = "HTML / PDF Invoice"

SUPPORTED_FORMATS: tuple[str, ...] = (
    FORMAT_PLAIN_TEXT,
    FORMAT_ESCPOS,
    FORMAT_HTML_PDF,
)


@dataclass(slots=True)
class DesktopPrintConfig:
    """Saved printer, shop header, and receipt format preferences."""

    default_printer: str = ""
    preferred_format: str = FORMAT_PLAIN_TEXT
    receipt_columns: int = 42
    html_layout: str = "a4"
    shop_name: str = "NepaliPOS Store"
    shop_address: str = "Kathmandu, Nepal"
    shop_phone: str = ""
    shop_pan_vat: str = ""
    footer_note: str = "Thank you for your business!"
    cashier: str = ""
    next_bill_number: str = "INV-0001"
    auto_increment_bill: bool = True
    escpos_double_height_header: bool = True
    escpos_bold_total: bool = True
    escpos_cut_paper: bool = True
    escpos_open_cash_drawer: bool = False


def get_default_config_path() -> Path:
    """Return the user-level JSON config path for the desktop app."""
    return Path.home() / ".nepalipos_toolkit" / "desktop_config.json"


def _coerce_bool(raw: Any, fallback: bool) -> bool:
    return raw if isinstance(raw, bool) else fallback


def _coerce_int(raw: Any, fallback: int) -> int:
    if isinstance(raw, int) and not isinstance(raw, bool):
        return raw
    return fallback


def _coerce_str(raw: Any, fallback: str) -> str:
    return raw if isinstance(raw, str) else fallback


def load_config(path: Path | None = None) -> DesktopPrintConfig:
    """Load saved desktop print settings from JSON, falling back to defaults."""
    target = path or get_default_config_path()
    defaults = DesktopPrintConfig()
    if not target.exists():
        return defaults

    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return defaults

    if not isinstance(payload, dict):
        return defaults

    preferred_format = _coerce_str(payload.get("preferred_format"), defaults.preferred_format)
    if preferred_format not in SUPPORTED_FORMATS:
        preferred_format = defaults.preferred_format

    receipt_columns = _coerce_int(payload.get("receipt_columns"), defaults.receipt_columns)
    if receipt_columns not in (32, 42):
        receipt_columns = defaults.receipt_columns

    html_layout = _coerce_str(payload.get("html_layout"), defaults.html_layout)
    if html_layout not in ("80mm", "a4"):
        html_layout = defaults.html_layout

    return DesktopPrintConfig(
        default_printer=_coerce_str(payload.get("default_printer"), defaults.default_printer),
        preferred_format=preferred_format,
        receipt_columns=receipt_columns,
        html_layout=html_layout,
        shop_name=_coerce_str(payload.get("shop_name"), defaults.shop_name),
        shop_address=_coerce_str(payload.get("shop_address"), defaults.shop_address),
        shop_phone=_coerce_str(payload.get("shop_phone"), defaults.shop_phone),
        shop_pan_vat=_coerce_str(payload.get("shop_pan_vat"), defaults.shop_pan_vat),
        footer_note=_coerce_str(payload.get("footer_note"), defaults.footer_note),
        cashier=_coerce_str(payload.get("cashier"), defaults.cashier),
        next_bill_number=_coerce_str(payload.get("next_bill_number"), defaults.next_bill_number),
        auto_increment_bill=_coerce_bool(
            payload.get("auto_increment_bill"), defaults.auto_increment_bill
        ),
        escpos_double_height_header=_coerce_bool(
            payload.get("escpos_double_height_header"), defaults.escpos_double_height_header
        ),
        escpos_bold_total=_coerce_bool(
            payload.get("escpos_bold_total"), defaults.escpos_bold_total
        ),
        escpos_cut_paper=_coerce_bool(payload.get("escpos_cut_paper"), defaults.escpos_cut_paper),
        escpos_open_cash_drawer=_coerce_bool(
            payload.get("escpos_open_cash_drawer"), defaults.escpos_open_cash_drawer
        ),
    )


def save_config(config: DesktopPrintConfig, path: Path | None = None) -> Path:
    """Persist desktop print settings as formatted UTF-8 JSON."""
    target = path or get_default_config_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(asdict(config), indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return target
