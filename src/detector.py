"""
detector.py
Detects the type of input source: web URL, PDF, CSV, or Excel.
"""

import os
from urllib.parse import urlparse


def detect_source(input_path: str) -> str:
    """
    Detect the type of the input source.

    Args:
        input_path: A URL or local file path.

    Returns:
        One of: 'web', 'pdf', 'csv', 'excel', 'unknown'
    """
    path = input_path.strip()

    # --- Web URL detection ---
    parsed = urlparse(path)
    if parsed.scheme in ("http", "https") and parsed.netloc:
        return "web"

    # --- File-based detection ---
    ext = os.path.splitext(path)[1].lower()

    ext_map = {
        ".pdf": "pdf",
        ".csv": "csv",
        ".tsv": "csv",
        ".xlsx": "excel",
        ".xls": "excel",
        ".xlsm": "excel",
    }

    return ext_map.get(ext, "unknown")
