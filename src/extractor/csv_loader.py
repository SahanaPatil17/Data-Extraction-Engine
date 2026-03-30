"""
csv_loader.py
Robust loader for CSV, TSV, and Excel files.
Features:
  - Auto-detects delimiter (CSV/TSV)
  - Handles Excel (.xlsx, .xls, .xlsm) with multi-sheet support
  - Chunked reading for large files (configurable chunk size)
  - Schema inference: column names, dtypes, null counts
  - Graceful error handling
"""

import logging
import os
import time
from typing import Optional

import pandas as pd

logger = logging.getLogger(__name__)

CHUNK_SIZE = 10_000          # rows per chunk for large files
LARGE_FILE_THRESHOLD = 50    # MB — anything above this is "large"


# --------------------------------------------------------------------------- #
#  Helpers
# --------------------------------------------------------------------------- #

def _file_size_mb(path: str) -> float:
    return os.path.getsize(path) / (1024 * 1024)


def _schema(df: pd.DataFrame) -> dict:
    """Return a lightweight schema dict for the DataFrame."""
    return {
        "columns": list(df.columns),
        "dtypes": {col: str(dtype) for col, dtype in df.dtypes.items()},
        "null_counts": df.isnull().sum().to_dict(),
        "row_count": len(df),
        "col_count": len(df.columns),
    }


def _df_to_records(df: pd.DataFrame) -> list[dict]:
    """Convert DataFrame to JSON-serializable records (NaN → None)."""
    return df.where(pd.notnull(df), None).to_dict(orient="records")


# --------------------------------------------------------------------------- #
#  CSV / TSV
# --------------------------------------------------------------------------- #

def load_csv(file_path: str, max_rows: Optional[int] = None) -> dict:
    """
    Load a CSV or TSV file.

    Args:
        file_path: Path to the .csv or .tsv file.
        max_rows: If set, read at most this many rows (useful for previews).

    Returns:
        Structured dict with schema, records, and metadata.
    """
    logger.info("CSV loading started: %s", file_path)

    result = {
        "file": file_path,
        "source_type": "csv",
        "metadata": {},
        "schema": {},
        "records": [],
        "scraped_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "error": None,
    }

    if not os.path.isfile(file_path):
        result["error"] = f"File not found: {file_path}"
        logger.error(result["error"])
        return result

    try:
        ext = os.path.splitext(file_path)[1].lower()
        sep = "\t" if ext == ".tsv" else ","

        size_mb = _file_size_mb(file_path)
        result["metadata"]["file_size_mb"] = round(size_mb, 2)
        result["metadata"]["file_name"] = os.path.basename(file_path)

        if size_mb > LARGE_FILE_THRESHOLD and max_rows is None:
            # Chunked reading for large files
            logger.info("Large file detected (%.1f MB). Reading in chunks …", size_mb)
            chunks = []
            total_rows = 0
            for chunk in pd.read_csv(file_path, sep=sep, chunksize=CHUNK_SIZE,
                                     low_memory=False, on_bad_lines="skip"):
                chunks.append(chunk)
                total_rows += len(chunk)

            df = pd.concat(chunks, ignore_index=True)
            result["metadata"]["chunked"] = True
        else:
            df = pd.read_csv(
                file_path,
                sep=sep,
                nrows=max_rows,
                low_memory=False,
                on_bad_lines="skip",
            )
            result["metadata"]["chunked"] = False

        result["schema"] = _schema(df)
        result["records"] = _df_to_records(df)

    except Exception as exc:
        result["error"] = str(exc)
        logger.error("Failed to load CSV %s: %s", file_path, exc)

    return result


# --------------------------------------------------------------------------- #
#  Excel
# --------------------------------------------------------------------------- #

def load_excel(file_path: str, max_rows: Optional[int] = None) -> dict:
    """
    Load an Excel file (.xlsx / .xls / .xlsm).
    All sheets are extracted; each becomes its own entry.

    Returns a structured dict with one entry per sheet.
    """
    logger.info("Excel loading started: %s", file_path)

    result = {
        "file": file_path,
        "source_type": "excel",
        "metadata": {
            "file_name": os.path.basename(file_path),
            "file_size_mb": round(_file_size_mb(file_path), 2),
        },
        "sheets": {},
        "scraped_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "error": None,
    }

    if not os.path.isfile(file_path):
        result["error"] = f"File not found: {file_path}"
        logger.error(result["error"])
        return result

    try:
        ext = os.path.splitext(file_path)[1].lower()
        engine = "xlrd" if ext == ".xls" else "openpyxl"

        xl = pd.ExcelFile(file_path, engine=engine)
        result["metadata"]["sheet_names"] = xl.sheet_names

        for sheet_name in xl.sheet_names:
            try:
                df = xl.parse(sheet_name, nrows=max_rows)
                result["sheets"][sheet_name] = {
                    "schema": _schema(df),
                    "records": _df_to_records(df),
                    "error": None,
                }
            except Exception as sheet_exc:
                logger.warning("Error reading sheet '%s': %s", sheet_name, sheet_exc)
                result["sheets"][sheet_name] = {
                    "schema": {},
                    "records": [],
                    "error": str(sheet_exc),
                }

    except Exception as exc:
        result["error"] = str(exc)
        logger.error("Failed to load Excel %s: %s", file_path, exc)

    return result


# --------------------------------------------------------------------------- #
#  Unified entry point
# --------------------------------------------------------------------------- #

def load_tabular(file_path: str, max_rows: Optional[int] = None) -> dict:
    """
    Auto-dispatch to load_csv or load_excel based on file extension.
    """
    ext = os.path.splitext(file_path)[1].lower()
    if ext in (".xlsx", ".xls", ".xlsm"):
        return load_excel(file_path, max_rows=max_rows)
    return load_csv(file_path, max_rows=max_rows)
