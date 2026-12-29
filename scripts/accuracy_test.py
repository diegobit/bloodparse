#!/usr/bin/env python3
"""Tests the scoring of scripts/accuracy.py: style must not count, and mistakes must."""
import os
import pathlib
import tempfile
import unittest
from unittest import mock

from accuracy import cell_answer, common_length, find_all, letters, program_mark, score, spread, tables_in

MERGED = ("<table><tr><th rowspan=2>Name</th><th colspan=2>2024</th></tr><tr><th>Q1</th><th>Q2</th></tr>"
          "<tr><td>Rent</td><td>$ 1,200</td><td>(5.0)%</td></tr></table>")


class Style(unittest.TestCase):
    def same(self, kind, a, b):
        self.assertEqual(score(kind, a, b), 1.0)

    def test_marks_do_not_count(self):
        answer = "# Results\n\nThe *quick* fox, “so” called – x² is α."
        for text in ("Results\nThe quick fox, \"so\" called - x2 is α.",
                     "<h1>Results</h1><p>The <b>quick</b> fox, &quot;so&quot; called — x<sup>2</sup> is $\\alpha$.</p>",
                     "**RESULTS**\n\nThe [quick](http://a.b/c_(d)) fox, so called x2 is α.\n![pic](a.png)"):
            self.same("text", answer, text)
            self.same("sequence", answer, text)
            self.assertEqual(letters(answer), letters(text))

    def test_apostrophes_that_count_as_letters(self):
        self.assertEqual(letters("the stateʼs law"), letters("the state's law"))

    def test_words_split_at_a_line_end(self):
        self.same("text", "more information here", "more infor-\nmation here")
        self.same("text", "more infor-\nmation here", "more information here")
        self.same("text", "a fair-pay plan", "a fair-\npay plan")
        self.same("text", "a fair-\npay plan", "a fair-pay plan")
        self.same("text", "infor-\nmation", "infor-\nmation")

    def test_merged_cells_repeated_or_empty(self):
        for text in (MERGED,
                     "|Name|2024|2024|\n|---|---|---|\n|Name|Q1|Q2|\n|Rent|1,200|(5.0%)|",
                     "| Name | 2024 | |\n|:--|--:|--|\n| | Q1 | Q2 |\n| **Rent** | $1,200 | (5.0)% |"):
            self.same("tables", MERGED, text)

    def test_signs_in_cells_of_their_own(self):
        self.same("tables", "<table><tr><td>Rent</td><td>$5</td></tr><tr><td>Food</td><td>$7</td></tr></table>",
                  "|Rent|$|5|\n|--|--|--|\n|Food|$|7|")

    def test_languages_without_spaces(self):
        self.same("text", "京华时报 北京", "京华时报北京")


class Mistakes(unittest.TestCase):
    def test_words(self):
        self.assertAlmostEqual(score("text", "one two three four", "one two three"), 6 / 7)
        self.assertAlmostEqual(score("text", "one two", "one two three four"), 4 / 6)
        self.assertEqual(score("text", "one two", "onetwo"), 0)
        self.assertEqual(score("bag", {"one": 2, "two": 1}, "One, two, one."), 1)
        self.assertEqual(score("text", "one", ""), 0)

    def test_order(self):
        self.assertEqual(common_length("abcd", "acbd"), 3)
        self.assertEqual(common_length("abc", "xyz"), 0)
        self.assertEqual(score("sequence", "a b c d", "c d a b"), 0.5)
        self.assertEqual(score("sequence", "a b c d e f", "a"), 0)
        pairs = [[letters("First part."), letters("Second part."), 0]]
        self.assertEqual(score("pairs", pairs, "First\npart. Then: Second part"), 1)
        self.assertEqual(score("pairs", pairs, "Second part. First part."), 0)
        self.assertEqual(score("pairs", pairs, "First Second part. part."), 0)

    def test_finding_with_wrong_letters(self):
        text = letters("It was the best of times, it was the worst of tirnes")
        self.assertEqual(len(find_all(letters("the worst of times"), text, 2)), 1)
        self.assertFalse(find_all(letters("the worst of times"), text, 1))
        self.assertFalse(find_all(letters("the worst of times"), text, 0))
        self.assertEqual(find_all("abcdefgh", "xbcdefgh", 1), {0})

    def test_tables(self):
        want = "|a|b|\n|--|--|\n|1|2|"
        self.assertEqual(score("tables", want, "a b\n1 2"), 0)
        self.assertEqual(score("tables", want, "|a|b|\n|--|--|\n|2|1|"), 0.25)
        self.assertLess(score("tables", want, want + "\n\n|x|y|\n|--|--|\n|3|4|"), 1)
        self.assertEqual(score("tables", "|a|-5|\n|--|--|\n|b|7|", "|a|5|\n|--|--|\n|b|7|"), 0.5)

    def test_cells(self):
        def ask(text, **test):
            return cell_answer({"max_diffs": 0, **test}, [spread(rows, True) for rows in tables_in(text)])
        for text in (MERGED, "|Name|2024||\n|--|--|--|\n||Q1|Q2|\n|Rent|1,200|(5.0)|"):
            self.assertTrue(ask(text, cell="Q2", left="Q1", down="(5.0)%"))
            self.assertTrue(ask(text, cell="(5.0)%", top_heading="2024", left_heading="Rent"))
            self.assertFalse(ask(text, cell="1,200", right="Rent"))
            self.assertFalse(ask(text, cell="1,201", left="Rent"))


class Outputs(unittest.TestCase):
    def test_a_new_program_is_run_again(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(os.environ, {"PATH": folder}):
            program, marks = pathlib.Path(folder, "reader"), []
            for text in ("one", "two"):
                program.write_text(text)
                program.chmod(0o755)
                marks.append((program_mark("reader {pdf}"), program_mark(f"{program} {{pdf}}")))
            self.assertNotEqual(marks[0][0], marks[1][0])
            self.assertNotEqual(marks[0][1], marks[1][1])
            self.assertEqual(marks[1][0], program_mark("reader {pdf}"))


if __name__ == "__main__":
    unittest.main()
