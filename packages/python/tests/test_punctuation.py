"""Ported from LiteParse packages/python/tests/test_punctuation.py."""

import pytest

from bloodparse import LiteParse
from conftest import FIXTURES

PUNCTUATION = FIXTURES.parent / "packages/fixtures/typographic-punctuation.pdf"


@pytest.mark.parametrize(
    "options, expected",
    [
        ({}, "quote 'word' and \"word\"; range 1-2 - done"),
        ({"normalize_punctuation": False}, "quote ‘word’ and “word”; range 1–2 — done"),
    ],
)
def test_native_punctuation(options, expected):
    with LiteParse(ocr_enabled=False, quiet=True, **options) as parser:
        assert parser.get_config().normalize_punctuation == options.get("normalize_punctuation", True)
        assert parser.parse(PUNCTUATION).pages[0].text.strip() == expected
