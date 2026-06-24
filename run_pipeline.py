#!/usr/bin/env python3
"""
Phase 1: Extract references section text from PDF.
No API keys, no LLM calls — pure PyMuPDF extraction.

Usage:
  python run_pipeline.py paper.pdf -o results/

Requirements: pip install pymupdf
"""

import sys, os, json, argparse
from pathlib import Path

# --- Local tool ---
sys.path.insert(0, str(Path(__file__).parent))
from tools.pdf_extractor import extract_text_smart


def main():
    parser = argparse.ArgumentParser(description="PDF Reference Text Extraction (Phase 1)")
    parser.add_argument("pdf", help="Path to PDF file")
    parser.add_argument("-o", "--output", required=True, help="Output directory")
    args = parser.parse_args()

    pdf_path = args.pdf
    if not Path(pdf_path).exists():
        print(f"❌ File not found: {pdf_path}")
        sys.exit(1)

    pdf_name = Path(pdf_path).stem
    os.makedirs(args.output, exist_ok=True)

    print(f"📄 Extracting text from {Path(pdf_path).name}...")
    text_data = extract_text_smart(pdf_path, refs_only=True)
    refs_text = text_data["refs_text"]
    full_text = text_data["full_text"]

    print(f"   Full text: {len(full_text):,} chars, {text_data['total_pages']} pages")
    print(f"   References section: {len(refs_text):,} chars")

    if len(refs_text) < 200:
        print("❌ References section too short or not found")
        sys.exit(1)

    # Save references text for Claude to parse
    refs_path = os.path.join(args.output, f"{pdf_name}_refs_text.txt")
    with open(refs_path, "w", encoding="utf-8") as f:
        f.write(refs_text)

    # Also save metadata
    meta_path = os.path.join(args.output, f"{pdf_name}_meta.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump({
            "file": Path(pdf_path).name,
            "total_pages": text_data["total_pages"],
            "total_chars": text_data["total_chars"],
            "refs_char_count": len(refs_text),
            "refs_start_pos": text_data["refs_start_pos"],
        }, f, indent=2)

    print(f"   ✅ References text saved to {refs_path}")
    print(f"\n📋 Next: Claude reads the references text and extracts structured refs")
    print(f"   Then: validate EACH ref individually with WebSearch")


if __name__ == "__main__":
    main()
