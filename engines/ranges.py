"""1-based page range parser and validator for PDFuse split, extract, and image exports."""

from __future__ import annotations

import re
from dataclasses import dataclass

_RANGE_PART_RE = re.compile(r"^\s*(\d+)\s*(?:[-–—]\s*(\d+))?\s*$")


class RangeParseError(ValueError):
    """Raised when a user-supplied page range expression is invalid."""


@dataclass(frozen=True)
class NamedRangeSection:
    name: str
    pages_zero_based: list[int]  # 0-based indices in order


def parse_page_ranges(expr: str, total_pages: int) -> list[int]:
    """Parse a 1-based page range expression like '1-3, 5, 7–9' into 0-based indices.

    Validates bounds strictly against total_pages and rejects invalid/reversed entries.
    """
    if total_pages <= 0:
        raise RangeParseError("Document has no pages.")
    raw = (expr or "").strip()
    if not raw:
        raise RangeParseError("Enter at least one page number or range (for example: 1-3, 5).")

    result: list[int] = []
    tokens = [t.strip() for t in raw.split(",")]
    for token in tokens:
        if not token:
            raise RangeParseError(f"Empty item in range expression: '{expr}'.")
        match = _RANGE_PART_RE.match(token)
        if not match:
            raise RangeParseError(
                f"Invalid page range '{token}'. Use numbers and hyphens like 1-3, 5, 7-9."
            )
        start = int(match.group(1))
        end = int(match.group(2)) if match.group(2) is not None else start

        if start < 1 or end < 1:
            raise RangeParseError(f"Page numbers are 1-based and must be >= 1 (got '{token}').")
        if start > total_pages or end > total_pages:
            raise RangeParseError(
                f"Range '{token}' is out of bounds for a {total_pages}-page plan."
            )
        if start > end:
            raise RangeParseError(
                f"Reversed range '{token}'. Start page ({start}) must be <= end page ({end})."
            )

        for page_num in range(start, end + 1):
            result.append(page_num - 1)

    if not result:
        raise RangeParseError("Range produced zero pages.")
    return result


def parse_named_sections(
    sections: list[dict[str, str]], total_pages: int
) -> list[NamedRangeSection]:
    """Validate named split sections and return clean 0-based page lists."""
    if not sections:
        raise RangeParseError("Add at least one split section.")

    parsed: list[NamedRangeSection] = []
    for idx, sec in enumerate(sections, start=1):
        name = (sec.get("name") or f"Section {idx}").strip() or f"Section {idx}"
        expr = sec.get("ranges") or ""
        pages = parse_page_ranges(expr, total_pages)
        parsed.append(NamedRangeSection(name=name, pages_zero_based=pages))
    return parsed
