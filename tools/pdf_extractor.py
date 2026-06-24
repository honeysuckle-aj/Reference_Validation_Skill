#!/usr/bin/env python3
"""
PDF Text Extractor for Reference Validation.

Extracts clean text from academic PDFs using PyMuPDF (fitz).
Handles both text-based and scanned/image-based PDFs.
Identifies the References/Bibliography section automatically.

Usage:
    python pdf_extractor.py <pdf_path> [--json] [--refs-only]
    python pdf_extractor.py paper.pdf --json > extracted.json
    python pdf_extractor.py paper.pdf --refs-only > refs.txt
"""

import sys
import json
import re
from pathlib import Path

try:
    import fitz  # pymupdf
except ImportError:
    print("ERROR: pymupdf is required. Install with: pip install pymupdf", file=sys.stderr)
    sys.exit(1)


# Common section headers for reference sections in academic papers
REFERENCE_HEADERS = [
    "References",
    "Bibliography",
    "REFERENCES",
    "BIBLIOGRAPHY",
    "References and Notes",
    "Literature Cited",
    "Works Cited",
]


def extract_text(pdf_path: str) -> dict:
    """
    Extract text from a PDF file with page-level metadata.

    Args:
        pdf_path: Path to the PDF file.

    Returns:
        dict with keys: file, total_pages, total_chars, pages, full_text
    """
    doc = fitz.open(pdf_path)
    pages = []
    full_text_parts = []

    for i, page in enumerate(doc):
        text = page.get_text()
        pages.append({
            "page_num": i + 1,
            "char_count": len(text),
            "text": text,
        })
        full_text_parts.append(text)

    doc.close()
    full_text = "\n".join(full_text_parts)

    return {
        "file": Path(pdf_path).name,
        "total_pages": len(pages),
        "total_chars": len(full_text),
        "pages": pages,
        "full_text": full_text,
    }


def find_references_section(full_text: str) -> tuple[int, str]:
    """
    Find the References/Bibliography section in the paper text.

    Searches from the second half of the text to avoid matching
    "References" mentions in the introduction or table of contents.
    Returns the last occurrence as it's typically the actual reference list.

    Args:
        full_text: The complete extracted text of the paper.

    Returns:
        Tuple of (start_position, section_text). If not found, returns
        (-1, last 30000 chars of text) as a fallback.
    """
    search_start = len(full_text) // 2
    found_pos = -1

    for header in REFERENCE_HEADERS:
        pos = full_text.rfind(header, search_start)
        if pos != -1 and (found_pos == -1 or pos > found_pos):
            found_pos = pos

    if found_pos != -1:
        section_text = full_text[found_pos:]
        return found_pos, section_text
    else:
        # Fallback: return the last portion of text (appendix or end matter)
        return -1, full_text[-30000:]


def extract_text_smart(pdf_path: str, refs_only: bool = False) -> dict:
    """
    Extract text with smart reference section detection.

    Args:
        pdf_path: Path to the PDF file.
        refs_only: If True, only return the references section.

    Returns:
        dict with keys matching the extract_text output, plus:
        - refs_start_pos: position where references section starts
        - refs_text: the references section text
        - text_for_extraction: the optimal text for LLM extraction
    """
    result = extract_text(pdf_path)
    full_text = result["full_text"]

    refs_start, refs_text = find_references_section(full_text)

    # Limit references text to reasonable size for LLM processing
    MAX_REFS_CHARS = 25000
    if len(refs_text) > MAX_REFS_CHARS:
        refs_text = refs_text[:MAX_REFS_CHARS]

    result["refs_start_pos"] = refs_start
    result["refs_text"] = refs_text
    result["text_for_extraction"] = refs_text if refs_only else full_text

    return result


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    pdf_path = sys.argv[1]
    if not Path(pdf_path).exists():
        print(f"ERROR: File not found: {pdf_path}", file=sys.stderr)
        sys.exit(1)

    output_json = "--json" in sys.argv
    refs_only = "--refs-only" in sys.argv

    result = extract_text_smart(pdf_path, refs_only=refs_only)

    if output_json:
        # For JSON output, include full text but exclude per-page breakdown to save space
        output = {
            "file": result["file"],
            "total_pages": result["total_pages"],
            "total_chars": result["total_chars"],
            "refs_start_pos": result["refs_start_pos"],
            "refs_char_count": len(result["refs_text"]),
            "refs_text": result["refs_text"],
            "full_text": result["full_text"],
        }
        # Print sizes for the user to see
        print(f"// File: {output['file']}", file=sys.stderr)
        print(f"// Pages: {output['total_pages']}", file=sys.stderr)
        print(f"// Total chars: {output['total_chars']:,}", file=sys.stderr)
        print(f"// Refs section chars: {output['refs_char_count']:,}", file=sys.stderr)
        print(json.dumps(output, ensure_ascii=False, indent=2))
    elif refs_only:
        print(result["refs_text"])
    else:
        print(result["full_text"])


if __name__ == "__main__":
    main()
