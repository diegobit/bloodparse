"""Ported from the tests of LiteParse crates/liteparse/src/search.rs, with some more."""

from bloodparse import TextItem, search_items


def make_item(text, x, y, width):
    return TextItem(text=text, x=x, y=y, width=width, height=12.0, font_name="Arial", font_size=12.0)


def test_single_item_match():
    results = search_items([make_item("hello world", 0, 0, 80)], "hello world")
    assert [item.text for item in results] == ["hello world"]


def test_multi_item_phrase():
    # three items on the same line with gaps large enough to insert spaces
    items = [make_item("0°C", 0, 0, 20), make_item("to", 30, 0, 12), make_item("70°C", 52, 0, 24)]
    (result,) = search_items(items, "0°C to 70°C")
    assert (result.text, result.x, result.width) == ("0°C to 70°C", 0, 76)


def test_case_insensitive():
    assert len(search_items([make_item("Hello World", 0, 0, 80)], "hello world")) == 1


def test_case_sensitive_no_match():
    assert search_items([make_item("Hello World", 0, 0, 80)], "hello world", case_sensitive=True) == []


def test_no_match():
    assert search_items([make_item("foo bar", 0, 0, 40)], "baz") == []


def test_empty_phrase_matches_nothing():
    items = [make_item(text, 0, y, 30) for y, text in enumerate(["alpha", "beta", "gamma"])]
    assert search_items(items, "") == []


def test_multiple_matches():
    items = [make_item("hello", 0, 0, 30), make_item("world", 0, 20, 30), make_item("hello", 0, 40, 30)]
    assert len(search_items(items, "hello")) == 2


def test_items_that_touch_are_joined_without_a_space():
    items = [make_item("in", 0, 0, 10), make_item("voice", 10, 0, 20), make_item("no", 40, 0, 10)]
    (result,) = search_items(items, "voice no")
    assert (result.x, result.width) == (10, 40)
    assert len(search_items(items, "INVOICE")) == 1


def test_a_match_on_the_result_of_a_parse(sample_pdf):
    from bloodparse import LiteParse

    page = LiteParse(ocr_enabled=False, quiet=True).parse(sample_pdf).pages[0]
    (result,) = search_items(page.text_items, "sample pdf")
    assert (result.x, result.y) == (page.text_items[0].x, page.text_items[0].y)
