# Multi-Source Data Extraction Engine

A robust, modular pipeline that scrapes data from **websites**, **PDFs**, **CSV/TSV**, and **Excel** files, cleans the content, and stores everything as structured **JSON**.

---

Project Demo link - https://drive.google.com/drive/folders/19GJCnjZnQiGinSgoFb3wXdBtRD9UMA8B

---

## Project structure

```
Data_Extraction_Engine/
├── data/                   # sample inputs
├── logs/                   # rotating log files (auto-created)
├── output/                 # JSON extraction results (auto-created)
├── requirements.txt
└── src/
    ├── main.py             # CLI entry point
    ├── app.py              # Streamlit dashboard
    ├── detector.py         # source-type detection
    ├── extractor/
    │   ├── web_extractor.py   # async, concurrent Playwright scraper
    │   ├── pdf_extractor.py   # PyMuPDF — per-page + metadata
    │   └── csv_loader.py      # CSV / TSV / Excel with chunked loading
    ├── cleaner/
    │   └── cleaning.py        # unicode normalisation + whitespace cleanup
    └── utils/
        └── logger.py          # rotating file + console logger
```

---

## Installation

```bash
pip install -r requirements.txt
playwright install chromium   # download the Chromium browser
```

---

## Usage

### CLI — single input

```bash
cd src

# Website
python main.py --input https://example.com

# PDF
python main.py --input ../data/report.pdf

# CSV / Excel
python main.py --input ../data/data.csv

# Custom output name
python main.py --input https://example.com --output my_result.json
```

### CLI — batch mode

Create a plain-text file with one URL or path per line:

```
https://site1.com
https://site2.com
../data/report.pdf
../data/data.xlsx
```

Then run:

```bash
python main.py --batch inputs.txt --output batch_results.json
```

Web URLs are scraped **concurrently** (up to 5 tabs in parallel); file-based sources are processed sequentially.

### Streamlit dashboard

```bash
cd src
streamlit run app.py
```

Open `http://localhost:8501` in your browser.

---

## Output format

All results are saved to `output/output.json`.

### Web result

```json
{
  "source_type": "web",
  "input": "https://example.com",
  "extracted_at": "2024-01-01T12:00:00Z",
  "data": {
    "url": "https://example.com",
    "title": "Example Domain",
    "body_text": "...",
    "headings": [{"level": "H1", "text": "Example Domain"}],
    "paragraphs": ["..."],
    "links": [{"text": "More info", "href": "https://..."}],
    "scraped_at": "2024-01-01T12:00:00Z",
    "error": null
  }
}
```

### PDF result

```json
{
  "source_type": "pdf",
  "input": "../data/report.pdf",
  "data": {
    "metadata": {"title": "...", "author": "...", "page_count": 10},
    "pages": [{"page_num": 1, "text": "...", "links": [], "has_images": false}],
    "full_text": "..."
  }
}
```

### CSV / Excel result

```json
{
  "source_type": "csv",
  "input": "../data/data.csv",
  "data": {
    "schema": {"columns": ["col1", "col2"], "row_count": 1000},
    "records": [{"col1": "value", "col2": 42}]
  }
}
```

---

## Key improvements over v1

| Area | Before | After |
|---|---|---|
| Web scraper | Sync, single tab, `headless=False` | Async, up to 5 concurrent tabs, always headless |
| Web retry | None | Exponential backoff, 3 attempts |
| Web metadata | Body text only | Title, headings, paragraphs, links, timestamps |
| PDF extraction | Text only | Per-page text, embedded links, image flags, doc metadata |
| CSV loading | Basic `read_csv` | Chunked loading for large files, schema inference, null counts |
| Excel | Not supported | Multi-sheet extraction via openpyxl / xlrd |
| Text cleaning | Regex strip | Unicode normalisation, control char removal, line normalisation |
| Logging | Basic `basicConfig` | Rotating file handler + console, per-module loggers |
| Batch mode | Not supported | Concurrent web + sequential file processing |
| CLI | Interactive only | `--input`, `--batch`, `--output` flags |
| Output | Flat string content | Structured nested JSON with metadata |
