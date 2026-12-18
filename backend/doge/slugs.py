"""Readable, lasting addresses for pages: "Tamil Nadu" → "tamil-nadu"."""

from __future__ import annotations

import re
import unicodedata


def ascii_fold(text: str) -> str:
    """Lower case without accents: "Pondichéry" → "pondichery"."""
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", ascii_fold(text)).strip("-")
