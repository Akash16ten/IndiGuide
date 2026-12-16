"""Turns each downloaded page into tagged sections.

    python scripts/clean.py

Reads data/raw/*.json and writes data/clean/*.json, keeping the provenance
block untouched so every section still knows where it came from.
"""

import json
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
CLEAN_DIR = BASE_DIR / "data" / "clean"

# Headings that appear on these scheme pages. Any that are present are used,
# in the order they appear; the text between two headings becomes a section.
KNOWN_HEADINGS = [
    "Objectives",
    "Scope",
    "Eligibility",
    "Selection",
    "Nature & Duration of Support",
    "Duration of Support",
    "Financial Assistance",
    "Guidelines",
    "Application Procedure",
    "How To Apply Online",
    "Important Dates",
    "Terms and Conditions",
]

# Everything from the first of these onwards is site furniture, not content.
FOOTER_MARKERS = [
    "Copyright ©",
    "About Us\n- Vision",
    "Other links\n- Contact Us",
]


def trim(text):
    """Drop the navigation header and the site footer."""
    for marker in FOOTER_MARKERS:
        if marker in text:
            text = text.split(marker, 1)[0]

    # Start at the first heading we recognise, so the top menu is dropped.
    found = find_headings(text)
    if found:
        text = text[found[0][0]:]
    return text.strip()


def find_headings(text):
    """Where each heading starts, ignoring ones nested inside a longer heading.

    "Duration of Support" also occurs inside "Nature & Duration of Support",
    so the longest heading wins and the shorter match is ignored.
    """
    claimed = []   # (start, end) of headings already accepted
    found = []
    for heading in sorted(KNOWN_HEADINGS, key=len, reverse=True):
        start = text.find(heading)
        if start == -1:
            continue
        if any(begin <= start < stop for begin, stop in claimed):
            continue
        claimed.append((start, start + len(heading)))
        found.append((start, heading))
    return sorted(found, key=lambda pair: pair[0])


def split_sections(text):
    """Split trimmed text into [{'section': name, 'text': body}, ...]."""
    found = find_headings(text)
    if not found:
        return [{"section": "Overview", "text": text}] if text else []

    sections = []
    for index, (start, heading) in enumerate(found):
        end = found[index + 1][0] if index + 1 < len(found) else len(text)
        body = text[start:end].strip()
        if body:
            sections.append({"section": heading, "text": body})
    return sections


def main():
    files = sorted(RAW_DIR.glob("*.json")) if RAW_DIR.exists() else []
    if not files:
        print("Nothing in data/raw/. Run: python scripts/scraper.py --all")
        return 1

    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    for path in files:
        record = json.loads(path.read_text(encoding="utf-8"))
        sections = split_sections(trim(record["text"]))
        if not sections:
            print(f"  WARN  {record['scheme_id']}: no sections found, skipped")
            continue

        out = {
            "scheme_id": record["scheme_id"],
            "scheme_name": record["scheme_name"],
            "provenance": record["provenance"],
            "sections": sections,
        }
        (CLEAN_DIR / path.name).write_text(
            json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        names = ", ".join(section["section"] for section in sections)
        print(f"  OK    {record['scheme_id']}: {len(sections)} sections ({names})")

    print("\nNext: python scripts/embed.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
