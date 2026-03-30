"""
cleaning.py
Text cleaning and normalization pipeline.
Works on raw strings extracted from web pages or PDFs.
"""

import logging
import re
import unicodedata

logger = logging.getLogger(__name__)


# --------------------------------------------------------------------------- #
#  Text cleaning
# --------------------------------------------------------------------------- #

def clean_text(text: str) -> str:
    """
    Full cleaning pipeline for raw text:
      1. Normalize unicode (NFC)
      2. Collapse whitespace (tabs, newlines, multiple spaces → single space)
      3. Remove non-printable / control characters
      4. Strip leading / trailing whitespace
      5. Collapse excessive blank lines (keep structure readable)

    Args:
        text: Raw text string.

    Returns:
        Cleaned text string.
    """
    if not text or not isinstance(text, str):
        return ""

    # 1. Unicode normalization
    text = unicodedata.normalize("NFC", text)

    # 2. Remove control characters (keep newlines and tabs)
    text = "".join(
        ch for ch in text
        if unicodedata.category(ch)[0] != "C" or ch in ("\n", "\t", "\r")
    )

    # 3. Normalize line endings
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # 4. Replace tabs with a single space
    text = text.replace("\t", " ")

    # 5. Collapse multiple spaces on the same line
    text = re.sub(r"[ ]{2,}", " ", text)

    # 6. Collapse more than two consecutive blank lines → two
    text = re.sub(r"\n{3,}", "\n\n", text)

    # 7. Strip per-line whitespace
    lines = [line.strip() for line in text.splitlines()]
    text = "\n".join(lines)

    return text.strip()


def clean_records(records: list[dict]) -> list[dict]:
    """
    Clean all string values inside a list of dicts (e.g. CSV records).
    Non-string values are left untouched.
    """
    cleaned = []
    for rec in records:
        cleaned_rec = {}
        for key, val in rec.items():
            if isinstance(val, str):
                cleaned_rec[key] = val.strip()
            else:
                cleaned_rec[key] = val
        cleaned.append(cleaned_rec)
    return cleaned


def normalize_web_result(data: dict) -> dict:
    """
    Clean the text fields inside a web extraction result dict.
    """
    if not isinstance(data, dict):
        return data

    if data.get("body_text"):
        data["body_text"] = clean_text(data["body_text"])

    if data.get("paragraphs"):
        data["paragraphs"] = [clean_text(p) for p in data["paragraphs"] if p.strip()]

    if data.get("headings"):
        for h in data["headings"]:
            if "text" in h:
                h["text"] = h["text"].strip()

    return data


def normalize_pdf_result(data: dict) -> dict:
    """
    Clean the text fields inside a PDF extraction result dict.
    """
    if not isinstance(data, dict):
        return data

    if data.get("full_text"):
        data["full_text"] = clean_text(data["full_text"])

    for page in data.get("pages", []):
        if "text" in page:
            page["text"] = clean_text(page["text"])

    return data
