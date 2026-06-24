#!/usr/bin/env python3
"""
Reference Validation Report Generator.

Generates a color-coded Markdown report from validation results.
Supports two-dimensional verdicts:
  - Existence: REAL (🟢) | HALLUCINATION (🔴) | UNCERTAIN (🟡)
  - Topic Relevance: directly_relevant (🟢) | somewhat_relevant (🟡) |
                       tangential (🔵) | unrelated (🔴)

Usage:
    python report_generator.py <results.json> [--output report.md]
    python report_generator.py results.json --output validation_report.md

Input JSON format (matches SKILL.md Phase 2 schema):
{
  "file": "paper.pdf",
  "extraction": {
    "total_references": 64
  },
  "validations": [
    {
      "index": 1,
      "title": "Paper Title",
      "authors": ["Author A.", "Author B."],
      "date": "2024",
      "venue": "CVPR",
      "arxiv_id": "2401.00001",
      "verdict": "real",
      "confidence": 0.95,
      "reasoning": "Found on arXiv with matching title and authors.",
      "evidence": ["https://arxiv.org/abs/2401.00001"],
      "arxiv_check": "match",
      "venue_match": "yes",
      "venue_found": "CVPR 2024",
      "evidence_check": "not_checked",
      "topic_relevance": "directly_relevant",
      "topic_relevance_score": 0.92,
      "topic_analysis": "Both papers address document image dewarping...",
      "search_rounds": 2
    }
  ]
}
"""

import sys
import json
from pathlib import Path
from datetime import datetime
from typing import List


# Emoji and color indicators for existence verdicts
VERDICT_CONFIG = {
    "real": {
        "emoji": "✅",
        "label": "REAL",
        "badge": "🟢 Real",
    },
    "hallucination": {
        "emoji": "❌",
        "label": "HALLUCINATION",
        "badge": "🔴 Hallucination",
    },
    "uncertain": {
        "emoji": "⚠️",
        "label": "UNCERTAIN",
        "badge": "🟡 Uncertain",
    },
}

# Topic relevance indicators
TOPIC_RELEVANCE_CONFIG = {
    "directly_relevant": {
        "emoji": "🎯",
        "label": "Directly Relevant",
        "badge": "🟢 Directly Relevant",
        "description": "Same research problem area — natural reference",
    },
    "somewhat_relevant": {
        "emoji": "🔗",
        "label": "Somewhat Relevant",
        "badge": "🟡 Somewhat Relevant",
        "description": "Related field or shares techniques/context",
    },
    "tangential": {
        "emoji": "🔵",
        "label": "Tangential",
        "badge": "🔵 Tangential",
        "description": "Same broad discipline, different specific problem",
    },
    "unrelated": {
        "emoji": "🔴",
        "label": "Unrelated",
        "badge": "🔴 Unrelated",
        "description": "Different topic — citation may be erroneous",
    },
    "unknown": {
        "emoji": "❓",
        "label": "Unknown",
        "badge": "⬜ Unknown",
        "description": "No abstract available to analyze",
    },
    "N/A": {
        "emoji": "➖",
        "label": "N/A",
        "badge": "➖ N/A",
        "description": "Not analyzed (reference not verified as real)",
    },
    "error": {
        "emoji": "⚠️",
        "label": "Error",
        "badge": "⚠️ Analysis Error",
        "description": "Topic analysis failed",
    },
}


# Metadata integrity check indicators
ARXIV_CHECK_CONFIG = {
    "match": "✅ ID resolves, title matches",
    "mismatch": "🔴 ID resolves but title DIFFERS — wrong arXiv ID",
    "unreachable": "⚠️ arxiv.org page did not load",
    "no_id": "➖ No arXiv ID in citation",
}

VENUE_MATCH_CONFIG = {
    "yes": "✅ Matches search results",
    "no": "🔴 Conflicts with search results",
    "unknown": "➖ Could not confirm",
}

EVIDENCE_CHECK_CONFIG = {
    "reachable_match": "✅ URL resolves, content matches",
    "reachable_mismatch": "🔴 URL resolves but content mismatches",
    "unreachable": "⚠️ URL did not load",
    "not_checked": "➖ Not checked",
}


def load_results(json_path: str) -> dict:
    """Load validation results from JSON file."""
    with open(json_path, "r", encoding="utf-8") as f:
        return json.load(f)


def generate_summary_table(validations: List[dict]) -> str:
    """Generate summary statistics tables: existence + topic relevance."""
    total = len(validations)
    existence_counts = {"real": 0, "hallucination": 0, "uncertain": 0}
    topic_counts = {}
    real_count = 0
    real_irrelevant_count = 0  # real but tangential or unrelated

    for v in validations:
        # Existence counts
        verdict = v.get("verdict", "uncertain")
        if verdict in existence_counts:
            existence_counts[verdict] += 1

        # Topic relevance counts
        topic = v.get("topic_relevance", "N/A")
        topic_counts[topic] = topic_counts.get(topic, 0) + 1

        if verdict == "real":
            real_count += 1
            if topic in ("tangential", "unrelated"):
                real_irrelevant_count += 1

    lines = [
        "## 📊 Summary",
        "",
        "### Existence Verification",
        "",
        "| Status | Count | Percentage |",
        "|--------|-------|------------|",
    ]

    for verdict, config in VERDICT_CONFIG.items():
        count = existence_counts[verdict]
        pct = (count / total * 100) if total > 0 else 0
        lines.append(f"| {config['emoji']} {config['label']} | {count} | {pct:.1f}% |")

    lines.append(f"| **Total** | **{total}** | **100%** |")
    lines.append("")

    # Topic relevance summary (only for real references)
    if real_count > 0:
        lines.extend([
            "### Topic Relevance (Real References Only)",
            "",
            "| Relevance | Count | Percentage |",
            "|-----------|-------|------------|",
        ])
        for key in ["directly_relevant", "somewhat_relevant", "tangential", "unrelated", "unknown", "error"]:
            count = topic_counts.get(key, 0)
            if count > 0:
                config = TOPIC_RELEVANCE_CONFIG.get(key, TOPIC_RELEVANCE_CONFIG["unknown"])
                pct = (count / real_count * 100) if real_count > 0 else 0
                lines.append(f"| {config['emoji']} {config['label']} | {count} | {pct:.1f}% |")

        lines.append("")
        if real_irrelevant_count > 0:
            lines.append(f"⚠️ **{real_irrelevant_count}** real references appear topically irrelevant — possible citation errors.")
            lines.append("")

    # Metadata integrity flags
    arxiv_mismatch = sum(1 for v in validations if v.get("arxiv_check") == "mismatch")
    venue_mismatch = sum(1 for v in validations if v.get("venue_match") == "no")
    evidence_mismatch = sum(1 for v in validations if v.get("evidence_check") == "reachable_mismatch")
    if arxiv_mismatch or venue_mismatch or evidence_mismatch:
        lines.extend(["### ⚠️ Metadata Integrity Flags", ""])
        if arxiv_mismatch:
            lines.append(f"- 🔴 **{arxiv_mismatch}** reference(s): arXiv ID resolves to a DIFFERENT paper (wrong ID).")
        if venue_mismatch:
            lines.append(f"- 🔴 **{venue_mismatch}** reference(s): cited venue conflicts with search results.")
        if evidence_mismatch:
            lines.append(f"- 🔴 **{evidence_mismatch}** reference(s): evidence URL resolves but content does not match.")
        lines.append("")

    # Confidence distribution
    confidences = [v.get("confidence", 0) for v in validations]
    avg_conf = sum(confidences) / len(confidences) if confidences else 0
    high_conf = sum(1 for c in confidences if c >= 0.8)
    med_conf = sum(1 for c in confidences if 0.5 <= c < 0.8)
    low_conf = sum(1 for c in confidences if c < 0.5)

    lines.extend([
        "### Confidence Distribution",
        "",
        "| Level | Count |",
        "|-------|-------|",
        f"| 🟢 High (≥0.8) | {high_conf} |",
        f"| 🟡 Medium (0.5-0.8) | {med_conf} |",
        f"| 🔴 Low (<0.5) | {low_conf} |",
        f"| **Average** | **{avg_conf:.2f}** |",
        "",
    ])

    return "\n".join(lines)


def generate_detailed_results(validations: List[dict]) -> str:
    """Generate detailed results for each reference including topic analysis."""
    lines = ["## 📋 Detailed Results", ""]

    for v in validations:
        verdict = v.get("verdict", "uncertain")
        existence_config = VERDICT_CONFIG.get(verdict, VERDICT_CONFIG["uncertain"])
        topic_rel = v.get("topic_relevance", "N/A")
        topic_config = TOPIC_RELEVANCE_CONFIG.get(topic_rel, TOPIC_RELEVANCE_CONFIG["N/A"])

        index = v.get("index", "?")
        title = v.get("title", "Unknown Title")
        authors = ", ".join(v.get("authors", [])) or "N/A"
        date = v.get("date", "N/A")
        venue = v.get("venue", "N/A")
        arxiv_id = v.get("arxiv_id", "N/A")
        confidence = v.get("confidence", 0)
        reasoning = v.get("reasoning", "No reasoning provided.")
        evidence = v.get("evidence", [])
        search_rounds = v.get("search_rounds", 1)

        # Metadata integrity fields
        arxiv_check = v.get("arxiv_check", "no_id")
        venue_match = v.get("venue_match", "unknown")
        venue_found = v.get("venue_found", "")
        evidence_check = v.get("evidence_check", "not_checked")

        # Topic relevance fields
        topic_score = v.get("topic_relevance_score", 0)
        topic_analysis = v.get("topic_analysis", "")

        # Build combined header
        if verdict == "real":
            header = f"{existence_config['emoji']} Reference #{index} — {existence_config['label']} | {topic_config['emoji']} {topic_config['label']}"
        else:
            header = f"{existence_config['emoji']} Reference #{index} — {existence_config['label']}"

        lines.append(f"### {header}")
        lines.append("")

        # Basic info table
        lines.append("| Field | Detail |")
        lines.append("|-------|--------|")
        lines.append(f"| **Title** | {title} |")
        lines.append(f"| **Authors** | {authors} |")
        lines.append(f"| **Date** | {date} |")
        lines.append(f"| **Venue** | {venue} |")
        lines.append(f"| **arXiv ID** | {arxiv_id} |")
        lines.append(f"| **Existence Confidence** | {confidence:.2f} |")
        lines.append(f"| **Search Rounds** | {search_rounds} |")
        # Metadata integrity rows (only show when applicable)
        if arxiv_id and arxiv_id != "N/A":
            lines.append(f"| **arXiv ID Check** | {ARXIV_CHECK_CONFIG.get(arxiv_check, ARXIV_CHECK_CONFIG['no_id'])} |")
        if venue and venue != "N/A":
            venue_cell = VENUE_MATCH_CONFIG.get(venue_match, VENUE_MATCH_CONFIG["unknown"])
            if venue_match == "no" and venue_found:
                venue_cell += f" (found: _{venue_found}_)"
            lines.append(f"| **Venue Check** | {venue_cell} |")
        if evidence_check and evidence_check != "not_checked":
            lines.append(f"| **Evidence URL Check** | {EVIDENCE_CHECK_CONFIG.get(evidence_check, EVIDENCE_CHECK_CONFIG['not_checked'])} |")
        lines.append("")

        lines.append(f"**Verification Reasoning**: {reasoning}")
        lines.append("")

        # Topic relevance section (only for real references)
        if verdict == "real":
            lines.append("#### 📝 Topic Relevance Analysis")
            lines.append("")
            lines.append("| Field | Detail |")
            lines.append("|-------|--------|")
            lines.append(f"| **Topic Relevance** | {topic_config['emoji']} {topic_config['label']} — {topic_config['description']} |")
            lines.append(f"| **Relevance Score** | {topic_score:.2f} |")
            lines.append("")

            if topic_analysis:
                lines.append(f"**Analysis**: {topic_analysis}")
                lines.append("")

        # Evidence
        if evidence:
            lines.append("**Evidence / Sources**:")
            for i, url in enumerate(evidence, 1):
                display_url = url if len(url) <= 100 else url[:97] + "..."
                lines.append(f"{i}. [{display_url}]({url})")
            lines.append("")

        lines.append("---")
        lines.append("")

    return "\n".join(lines)


def generate_report(results: dict) -> str:
    """
    Generate a complete Markdown validation report with topic analysis.

    Args:
        results: Validation results dict.

    Returns:
        Markdown string.
    """
    file_name = results.get("file", "Unknown")
    extraction = results.get("extraction", {})
    validations = results.get("validations", [])
    date_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    lines = [
        f"# 🔍 Reference Validation Report",
        "",
        f"**File**: `{file_name}`  ",
        f"**Generated**: {date_str}  ",
        f"**References Extracted**: {extraction.get('total_references', 0)}  ",
        "",
        "---",
        "",
    ]

    # Summary section
    lines.append(generate_summary_table(validations))

    # Detailed results
    lines.append(generate_detailed_results(validations))

    # Footer with enhanced legend
    lines.extend([
        "---",
        "",
        f"*Report generated by Reference Validation Skill at {date_str}*",
        "",
        "## Legend",
        "",
        "### Existence Verification",
        "| Symbol | Meaning |",
        "|--------|---------|",
        "| 🟢 ✅ REAL | Publication confirmed by ≥1 trusted external source with matching title & authors |",
        "| 🔴 ❌ HALLUCINATION | Publication not found in any source, or attribution error (wrong authors) |",
        "| 🟡 ⚠️ UNCERTAIN | Insufficient evidence to determine — search timed out or partial match only |",
        "",
        "### Topic Relevance (for REAL references)",
        "| Symbol | Meaning |",
        "|--------|---------|",
        "| 🎯 Directly Relevant | Same research problem — a natural, expected citation |",
        "| 🟡 Somewhat Relevant | Related field or shares techniques — reasonable citation |",
        "| 🔵 Tangential | Same broad field but different specific problem — may be padding |",
        "| 🔴 Unrelated | Completely different topic — possible citation error or padding |",
        "| ⬜ Unknown | No abstract available to analyze topic relevance |",
        "",
        "### Metadata Integrity Checks",
        "| Check | Meaning |",
        "|-------|---------|",
        "| arXiv ID Check | WebFetch `arxiv.org/abs/{id}` — confirms the ID resolves to the cited paper |",
        "| Venue Check | Advisory flag when the cited venue clearly conflicts with search results (preprint/year differences are ignored) |",
        "| Evidence URL Check | Optional — WebFetch the evidence URL to confirm it resolves and matches (enabled at startup) |",
    ])

    return "\n".join(lines)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    json_path = sys.argv[1]
    if not Path(json_path).exists():
        print(f"ERROR: File not found: {json_path}", file=sys.stderr)
        sys.exit(1)

    # Parse --output flag
    output_path = None
    for i, arg in enumerate(sys.argv):
        if arg == "--output" and i + 1 < len(sys.argv):
            output_path = sys.argv[i + 1]
            break

    results = load_results(json_path)
    report_md = generate_report(results)

    if output_path:
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(report_md)
        print(f"Report saved to: {output_path}", file=sys.stderr)
    else:
        print(report_md)


if __name__ == "__main__":
    main()
