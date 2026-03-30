"""
main.py
CLI entry point for the Multi-Source Data Extraction Engine.

Usage examples:
  # Single input (interactive)
  python main.py

  # Single input (direct)
  python main.py --input https://example.com
  python main.py --input ../data/report.pdf
  python main.py --input ../data/data.csv

  # Batch mode (newline-separated file of URLs/paths)
  python main.py --batch ../data/inputs.txt

  # Custom output file
  python main.py --input https://example.com --output ../output/results.json
"""

import argparse
import json
import logging
import os
import sys
import time

# Make src importable when running from the src directory
sys.path.insert(0, os.path.dirname(__file__))

from detector import detect_source
from extractor.web_extractor import extract_web, extract_web_batch
from extractor.pdf_extractor import extract_pdf, extract_pdf_batch
from extractor.csv_loader import load_tabular
from cleaner.cleaning import (
    clean_records,
    normalize_web_result,
    normalize_pdf_result,
)
from utils.logger import setup_logger

logger = logging.getLogger(__name__)

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "..", "output")


# --------------------------------------------------------------------------- #
#  Core processing
# --------------------------------------------------------------------------- #

def process_input(input_path: str) -> dict | None:
    """
    Detect, extract, and clean a single input.
    Returns a structured result dict or None on failure.
    """
    source_type = detect_source(input_path)
    logger.info("Processing [%s]: %s", source_type.upper(), input_path)

    if source_type == "web":
        raw = extract_web(input_path)
        data = normalize_web_result(raw)

    elif source_type == "pdf":
        raw = extract_pdf(input_path)
        data = normalize_pdf_result(raw)

    elif source_type in ("csv", "excel"):
        raw = load_tabular(input_path)
        # Clean string values in records
        if "records" in raw:
            raw["records"] = clean_records(raw["records"])
        data = raw

    else:
        logger.error("Unsupported source type for: %s", input_path)
        return None

    return {
        "source_type": source_type,
        "input": input_path,
        "extracted_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "data": data,
    }


def process_batch(inputs: list[str]) -> list[dict]:
    """
    Process a list of inputs.
    Web URLs are scraped concurrently; files are processed sequentially.
    """
    web_urls = [i for i in inputs if detect_source(i) == "web"]
    other = [i for i in inputs if detect_source(i) != "web"]

    results = []

    # --- Batch web scraping ---
    if web_urls:
        logger.info("Batch web scraping: %d URLs", len(web_urls))
        from extractor.web_extractor import extract_web_batch
        from cleaner.cleaning import normalize_web_result

        raw_web = extract_web_batch(web_urls)
        for url, raw in zip(web_urls, raw_web):
            results.append({
                "source_type": "web",
                "input": url,
                "extracted_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "data": normalize_web_result(raw),
            })

    # --- File-based sources ---
    for path in other:
        r = process_input(path)
        if r:
            results.append(r)

    return results


# --------------------------------------------------------------------------- #
#  Output
# --------------------------------------------------------------------------- #

def save_output(data, filename: str = "output.json") -> str:
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    out_path = os.path.join(OUTPUT_DIR, filename)

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False, default=str)

    logger.info("Output saved → %s", out_path)
    return out_path


# --------------------------------------------------------------------------- #
#  CLI
# --------------------------------------------------------------------------- #

def parse_args():
    parser = argparse.ArgumentParser(
        description="Multi-Source Data Extraction Engine",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--input", "-i",
        help="Single URL or file path to extract",
    )
    parser.add_argument(
        "--batch", "-b",
        help="Path to a plain-text file with one URL/path per line",
    )
    parser.add_argument(
        "--output", "-o",
        default="output.json",
        help="Output JSON filename (default: output.json)",
    )
    parser.add_argument(
        "--log-dir",
        default=os.path.join(os.path.dirname(__file__), "logs"),
        help="Directory for log files",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    setup_logger(log_dir=args.log_dir)

    # Determine inputs
    if args.batch:
        with open(args.batch, encoding="utf-8") as f:
            inputs = [line.strip() for line in f if line.strip()]
        logger.info("Batch mode: %d inputs loaded from %s", len(inputs), args.batch)
        results = process_batch(inputs)
        save_output(results, filename=args.output)

    elif args.input:
        result = process_input(args.input)
        if result:
            save_output(result, filename=args.output)
            print(f"\n✅ Extraction complete → output/{args.output}")
        else:
            print("❌ Extraction failed. Check logs for details.")
            sys.exit(1)

    else:
        # Interactive mode
        print("\n🔍 Multi-Source Data Extraction Engine")
        print("  Enter a website URL, or a path to a PDF / CSV / Excel file.")
        print("  For batch mode, use:  python main.py --batch inputs.txt\n")
        input_path = input("Input (URL or file path): ").strip()
        if not input_path:
            print("No input provided. Exiting.")
            sys.exit(0)

        result = process_input(input_path)
        if result:
            save_output(result, filename=args.output)
            print(f"\n✅ Extraction complete → output/{args.output}")
        else:
            print("❌ Extraction failed. Check logs for details.")
            sys.exit(1)


if __name__ == "__main__":
    main()
