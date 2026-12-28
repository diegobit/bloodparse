"""The PDF's outline. Ported from LiteParse packages/python/tests/test_outline.py."""

import json
import subprocess
import sys

from bloodparse import LiteParse, OutlineTarget


def test_outline_is_available_for_path_bytes_and_page_selection(pdfs):
    fixture = pdfs / "outline.pdf"
    parser = LiteParse(ocr_enabled=False, quiet=True)
    result = parser.parse(fixture)
    assert all(isinstance(entry, OutlineTarget) for entry in result.outline)
    assert [(item.level, item.title, item.page_index) for item in result.outline] == [
        (1, "Chapter 1", 0),
        (2, "Section 1.1", 0),
        (1, "Chapter 2", 1),
    ]
    assert all(item.y_pdf is None or isinstance(item.y_pdf, float) for item in result.outline)
    assert parser.parse(fixture.read_bytes()).outline == result.outline

    selected = LiteParse(ocr_enabled=False, quiet=True, target_pages="1").parse(fixture)
    assert len(selected.pages) == 1
    assert selected.outline == result.outline


def test_every_batch_contains_the_document_outline(pdfs):
    parser = LiteParse(ocr_enabled=False, quiet=True)
    batches = list(parser.parse_batches(pdfs / "outline.pdf", batch_size=1))
    assert len(batches) == 2
    assert batches[0].result.outline == batches[1].result.outline
    assert [item.title for item in batches[0].result.outline] == [
        "Chapter 1", "Section 1.1", "Chapter 2"
    ]


def test_missing_outline_is_an_empty_list(pdfs):
    parser = LiteParse(ocr_enabled=False, quiet=True)
    assert parser.parse(pdfs / "no_outline.pdf").outline == []


def test_cli_json_includes_the_outline(pdfs):
    completed = subprocess.run(
        [sys.executable, "-m", "bloodparse", "parse", str(pdfs / "outline.pdf"),
         "--format", "json", "--no-ocr", "--quiet"],
        capture_output=True, text=True, encoding="utf-8", check=True,
    )
    outline = json.loads(completed.stdout)["outline"]
    assert [(item["level"], item["title"], item["page_index"]) for item in outline] == [
        (1, "Chapter 1", 0), (2, "Section 1.1", 0), (1, "Chapter 2", 1)
    ]
    assert "y_pdf" in outline[0]
