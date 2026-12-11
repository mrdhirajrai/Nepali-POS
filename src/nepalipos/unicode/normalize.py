"""Unicode normalization helpers for Devanagari text."""

from __future__ import annotations

import re
import unicodedata
from typing import Literal

NormalizationForm = Literal["NFC", "NFKC"]

_WHITESPACE_RE = re.compile(r"\s+")


def normalize_devanagari(
    text: str,
    *,
    form: NormalizationForm = "NFC",
    collapse_whitespace: bool = False,
) -> str:
    """Normalize Devanagari Unicode text safely.

    Args:
        text: Input text string.
        form: Unicode normalization form (``"NFC"`` or ``"NFKC"``).
        collapse_whitespace: When True, strip outer whitespace and collapse
            internal whitespace runs to a single ASCII space.

    Returns:
        Normalized Unicode string.
    """
    if form not in ("NFC", "NFKC"):
        raise ValueError(f"Unsupported normalization form: {form!r}. Expected 'NFC' or 'NFKC'.")
    normalized = unicodedata.normalize(form, text)
    if collapse_whitespace:
        normalized = _WHITESPACE_RE.sub(" ", normalized).strip()
    return normalized
