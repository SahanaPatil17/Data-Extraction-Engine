"""
pdf_extractor.py
Large-scale PDF text extractor using PyMuPDF (fitz).
Features:
  - Per-page structured extraction
  - Metadata (title, author, page count, creation date)
  - Embedded link extraction
  - Image page detection
  - Batch / multi-file support
  - Graceful error handling
"""

import logging
import os
import time
from typing import Optional

import fitz  # PyMuPDF

logger = logging.getLogger(__name__)


# --------------------------------------------------------------------------- #
#  Single-file extraction
# --------------------------------------------------------------------------- #

def extract_pdf(file_path: str) -> dict:
    """
    Extract full content from a single PDF file.

    Returns a structured dict:
    {
        "file": <path>,
        "metadata": { title, author, page_count, creation_date },
        "pages": [ { page_num, text, links, has_images } ],
        "full_text": <all pages concatenated>,
        "error": <str or None>
    }
    """
    logger.info("PDF extraction started: %s", file_path)

    result = {
        "file": file_path,
        "metadata": {},
        "pages": [],
        "full_text": "",
        "scraped_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "error": None,
    }

    if not os.path.isfile(file_path):
        result["error"] = f"File not found: {file_path}"
        logger.error(result["error"])
        return result

    try:
        doc = fitz.open(file_path)

        # --- Document-level metadata ---
        meta = doc.metadata or {}
        result["metadata"] = {
            "title": meta.get("title", "").strip() or os.path.basename(file_path),
            "author": meta.get("author", "").strip(),
            "subject": meta.get("subject", "").strip(),
            "creator": meta.get("creator", "").strip(),
            "page_count": doc.page_count,
            "creation_date": meta.get("creationDate", ""),
            "modification_date": meta.get("modDate", ""),
            "file_size_bytes": os.path.getsize(file_path),
        }

        full_text_parts = []

        for page_num, page in enumerate(doc, start=1):
            try:
                # Text blocks (preserves reading order)
                text = page.get_text("text").strip()

                # Embedded links on the page
                links = [
                    lnk.get("uri", "")
                    for lnk in page.get_links()
                    if lnk.get("kind") == fitz.LINK_URI
                ]

                # Does the page contain raster images?
                has_images = len(page.get_images()) > 0

                page_entry = {
                    "page_num": page_num,
                    "text": text,
                    "links": [l for l in links if l],
                    "has_images": has_images,
                    "char_count": len(text),
                }

                result["pages"].append(page_entry)
                if text:
                    full_text_parts.append(text)

            except Exception as page_exc:
                logger.warning("Error on page %d of %s: %s", page_num, file_path, page_exc)
                result["pages"].append({
                    "page_num": page_num,
                    "text": "",
                    "links": [],
                    "has_images": False,
                    "char_count": 0,
                    "error": str(page_exc),
                })

        result["full_text"] = "\n\n".join(full_text_parts)
        doc.close()

    except Exception as exc:
        result["error"] = str(exc)
        logger.error("Failed to extract PDF %s: %s", file_path, exc)

    return result


# --------------------------------------------------------------------------- #
#  Batch extraction
# --------------------------------------------------------------------------- #

def extract_pdf_batch(file_paths: list[str]) -> list[dict]:
    """
    Extract multiple PDFs, returning a list of structured dicts.
    Continues on individual failures.
    """
    results = []
    for path in file_paths:
        results.append(extract_pdf(path))
    return results
