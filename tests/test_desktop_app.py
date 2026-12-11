from __future__ import annotations

import sys
import tkinter as tk
from pathlib import Path

import pytest

# Allow importing apps/desktop/app.py in tests
_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from apps.desktop.app import NepaliPOSApp  # noqa: E402


def test_desktop_app_smoke(tmp_path: Path) -> None:
    try:
        app = NepaliPOSApp(config_path=tmp_path / "desktop_config.json")
    except tk.TclError as exc:
        pytest.skip(f"No GUI display available: {exc}")

    try:
        app.update_idletasks()
        assert app.curr_formatted_var.get() == "Rs. 1,25,000.50"
        assert "1130.00" in app.vat_total_var.get()
        assert "553.70" in app.inv_grand_total_var.get()
        assert "VALID" in app.phone_status_var.get()

        # Exercise interactive callbacks
        app.curr_nepali_digits_var.set(True)
        app._run_currency()
        assert "१,२५,०००.५०" in app.curr_formatted_var.get()

        app.inv_desc_var.set("Coffee")
        app.inv_qty_var.set("1")
        app.inv_price_var.set("150.00")
        app._add_invoice_item()
        assert len(app.inv_tree.get_children()) == 3

        app._run_unicode("to_ascii")
        assert "9841234567" in app.uni_output.get("1.0", "end-1c")
    finally:
        app.destroy()
