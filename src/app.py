"""
app.py  —  Streamlit UI for the Multi-Source Data Extraction Engine
Run from the src/ directory:
    streamlit run app.py
"""

import json
import logging
import os
import sys
import tempfile
import time

import streamlit as st

sys.path.insert(0, os.path.dirname(__file__))

from detector import detect_source
from extractor.web_extractor import extract_web, extract_web_batch
from extractor.pdf_extractor import extract_pdf
from extractor.csv_loader import load_tabular
from cleaner.cleaning import (
    clean_records,
    normalize_web_result,
    normalize_pdf_result,
)
from utils.logger import setup_logger

setup_logger(log_dir=os.path.join(os.path.dirname(__file__), "logs"))
logger = logging.getLogger(__name__)

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "..", "output")

# ─────────────────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Data Extraction Engine",
    page_icon="🔍",
    layout="wide",
)

st.title("🔍 Multi-Source Data Extraction Engine")
st.caption("Extract structured data from websites, PDFs, CSV, and Excel files — output as JSON.")

# ─────────────────────────────────────────────────────────────────────────────
# Sidebar — settings
# ─────────────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.header("⚙️ Settings")
    output_filename = st.text_input("Output filename", value="output.json")
    show_raw_json = st.checkbox("Show raw JSON output", value=True)
    st.markdown("---")
    st.markdown("**Supported sources**")
    st.markdown("- 🌐 Website URL\n- 📄 PDF\n- 📊 CSV / TSV\n- 📗 Excel (.xlsx / .xls)")

# ─────────────────────────────────────────────────────────────────────────────
# Input section
# ─────────────────────────────────────────────────────────────────────────────
st.subheader("1️⃣  Input")

tab_single, tab_batch, tab_file = st.tabs(["Single URL", "Batch URLs", "Upload File"])

input_data = None          # single path/URL
batch_inputs: list[str] = []

with tab_single:
    url_input = st.text_input("Enter a website URL", placeholder="https://example.com")
    if url_input.strip():
        input_data = url_input.strip()

with tab_batch:
    st.write("Enter one URL per line:")
    batch_text = st.text_area("URLs", height=150, placeholder="https://site1.com\nhttps://site2.com")
    if batch_text.strip():
        batch_inputs = [line.strip() for line in batch_text.splitlines() if line.strip()]
        st.info(f"{len(batch_inputs)} URL(s) detected")

with tab_file:
    uploaded_file = st.file_uploader(
        "Upload a PDF, CSV, TSV, or Excel file",
        type=["pdf", "csv", "tsv", "xlsx", "xls"],
    )
    if uploaded_file is not None:
        temp_dir = tempfile.gettempdir()
        file_path = os.path.join(temp_dir, uploaded_file.name)
        with open(file_path, "wb") as f:
            f.write(uploaded_file.getbuffer())
        input_data = file_path
        st.success(f"File saved to temp: `{uploaded_file.name}`")

# ─────────────────────────────────────────────────────────────────────────────
# Extraction
# ─────────────────────────────────────────────────────────────────────────────
st.subheader("2️⃣  Extract")

run_btn = st.button("🚀 Run Extraction", type="primary")

if run_btn:
    result = None
    results_list = []

    # ── Batch web mode ──
    if batch_inputs:
        with st.spinner(f"Scraping {len(batch_inputs)} URLs …"):
            try:
                raw_list = extract_web_batch(batch_inputs)
                for url, raw in zip(batch_inputs, raw_list):
                    results_list.append({
                        "source_type": "web",
                        "input": url,
                        "extracted_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                        "data": normalize_web_result(raw),
                    })
                st.success(f"✅ Scraped {len(results_list)} URLs")
            except Exception as e:
                st.error(f"Batch scraping error: {e}")

    # ── Single input mode ──
    elif input_data:
        source_type = detect_source(input_data)
        st.write(f"Detected source: **{source_type.upper()}**")

        with st.spinner("Extracting …"):
            try:
                if source_type == "web":
                    raw = extract_web(input_data)
                    data = normalize_web_result(raw)

                elif source_type == "pdf":
                    raw = extract_pdf(input_data)
                    data = normalize_pdf_result(raw)

                elif source_type in ("csv", "excel"):
                    raw = load_tabular(input_data)
                    if "records" in raw:
                        raw["records"] = clean_records(raw["records"])
                    data = raw

                else:
                    st.error(f"Unsupported source: {source_type}")
                    data = None

                if data:
                    result = {
                        "source_type": source_type,
                        "input": input_data,
                        "extracted_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                        "data": data,
                    }
                    st.success("✅ Extraction successful!")

            except Exception as e:
                st.error(f"Extraction error: {e}")
                logger.exception("Extraction failed for %s", input_data)

    else:
        st.warning("Please provide at least one URL or upload a file before running.")

    # ── Display & save ──
    final = results_list if results_list else result

    if final:
        os.makedirs(OUTPUT_DIR, exist_ok=True)
        out_path = os.path.join(OUTPUT_DIR, output_filename)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(final, f, indent=2, ensure_ascii=False, default=str)

        if show_raw_json:
            st.subheader("📄 Output Preview")
            st.json(final)

        # ── Summary stats for tabular data ──
        if result and result.get("source_type") in ("csv", "excel"):
            data = result["data"]
            if "schema" in data:
                st.subheader("📊 Schema")
                schema = data["schema"]
                st.write(f"**Rows:** {schema.get('row_count')}  |  **Columns:** {schema.get('col_count')}")
                st.write("**Column types:**")
                st.json(schema.get("dtypes", {}))

        # ── Download button ──
        json_str = json.dumps(final, indent=2, ensure_ascii=False, default=str)
        st.download_button(
            label="⬇️ Download JSON",
            data=json_str,
            file_name=output_filename,
            mime="application/json",
        )
        st.caption(f"Saved to `{out_path}`")
