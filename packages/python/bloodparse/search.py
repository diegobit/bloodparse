"""Finds a phrase that can run over several text items. Ported from LiteParse crates/liteparse/src/search.rs."""

from typing import List

from ._f32 import f32
from .types import TextItem


def _separators(items: List[TextItem]) -> List[str]:
    """What goes before each item: nothing after one that it touches on the same line, else a space."""
    separators = [""]
    for previous, item in zip(items, items[1:]):
        size = previous.font_size if previous.font_size is not None else item.font_size
        font_size = f32(12.0 if size is None else size)
        same_line = abs(f32(f32(item.y) - f32(previous.y))) < f32(font_size * 0.5)
        end = f32(f32(previous.x) + f32(previous.width))
        gap = f32(f32(item.x) - end)
        touches = same_line and gap <= f32(font_size * f32(0.3))
        separators.append("" if touches else " ")
    return separators


def _merged(items: List[TextItem], phrase: str) -> TextItem:
    x = min(f32(item.x) for item in items)
    y = min(f32(item.y) for item in items)
    right = max(f32(f32(item.x) + f32(item.width)) for item in items)
    bottom = max(f32(f32(item.y) + f32(item.height)) for item in items)
    size = items[0].font_size
    return TextItem(
        text=phrase,
        x=x,
        y=y,
        width=f32(right - x),
        height=f32(bottom - y),
        font_name=items[0].font_name,
        font_size=None if size is None else f32(size),
    )


def search_items(
    items: List[TextItem],
    phrase: str,
    *,
    case_sensitive: bool = False,
) -> List[TextItem]:
    """
    Search text items for phrase matches, returning merged items with combined bounding boxes.

    A phrase may span multiple adjacent text items. This function concatenates
    consecutive items, finds matches, and returns synthetic merged TextItem
    objects with combined bounding boxes.

    Args:
        items: List of TextItem objects to search through.
        phrase: The phrase to search for.
        case_sensitive: Whether the search should be case-sensitive (default: False).

    Returns:
        List of TextItem objects representing the matched regions.
    """
    if not phrase:
        return []

    def normalize(text: str) -> str:
        return text if case_sensitive else text.lower()

    wanted = normalize(phrase)
    # LiteParse counts bytes
    longest = 2 * len(wanted.encode())
    separators = _separators(items)
    results: List[TextItem] = []
    start = 0
    while start < len(items):
        next_start = start + 1
        combined = ""
        for end in range(start, len(items)):
            if end > start:
                combined += separators[end]
            combined += items[end].text
            if wanted in normalize(combined):
                # leave out items at the start that the match doesn't need
                first = start
                while first < end:
                    skip = len(items[first].text) + len(separators[first + 1])
                    if wanted not in normalize(combined[skip:]):
                        break
                    combined = combined[skip:]
                    first += 1
                results.append(_merged(items[first : end + 1], phrase))
                next_start = end + 1
                break
            if len(combined.encode()) > longest:
                break
        start = next_start
    return results
