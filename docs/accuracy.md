# How accurately bloodparse reads

`scripts/accuracy.py` scores bloodparse and other programs on 1,788 real pages, against the
answers of three public test sets. One of the sets is by LlamaIndex, who also make LiteParse.
Measured on 2026-12-28 with bloodparse at 654bd2c. Each score is from 0 to 100, averaged over pages.

## Pages with text in the file
| What | Pages | bloodparse | LiteParse | pdfblood | bloody-markitdown | bpdf (sn41lz) | bpdf (aligunesv) | bloodparse, no OCR | LiteParse, no OCR |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| olmocr/order | 220 | 75.5 | 75.5 | 85.3 ▲ | 58.6 ▼ | 83.4 ▲ | 10.4 ▼ | 81.1 ▲ | 81.1 ▲ |
| olmocr/table cells | 173 | 59.8 | 59.8 | 69.5 ▲ | 26.4 ▼ | 0.0 ▼ | 16.1 ▼ | 60.8 | 60.8 |
| olmocr/tiny print | 39 | 48.0 | 48.0 | 70.6 ▲ | 65.3 ▲ | 96.4 ▲ | 30.1 ▼ | 72.8 ▲ | 72.8 ▲ |
| opendataloader/order | 199 | 97.3 | 97.3 | 98.9 ▲ | 93.4 ▼ | 94.5 ▼ | 68.0 ▼ | 97.5 ▲ | 97.5 ▲ |
| opendataloader/tables | 42 | 79.4 | 79.4 | 66.6 ▼ | 34.2 ▼ | 0.0 ▼ | 15.4 ▼ | 77.7 | 77.7 |
| opendataloader/words | 199 | 97.3 | 97.3 | 96.4 ▼ | 91.2 ▼ | 95.7 ▼ | 66.1 ▼ | 95.9 ▼ | 95.9 ▼ |
| parsebench/order | 389 | 71.2 | 71.2 | 76.2 ▲ | 67.6 ▼ | 74.6 ▲ | 51.0 ▼ | 72.7 ▲ | 72.7 ▲ |
| parsebench/tables | 496 | 73.4 | 73.4 | 85.1 ▲ | 28.7 ▼ | 0.0 ▼ | 28.5 ▼ | 73.2 | 73.2 |
| parsebench/words | 398 | 88.0 | 88.0 | 84.7 ▼ | 82.5 ▼ | 83.8 ▼ | 80.0 ▼ | 85.0 ▼ | 85.0 ▼ |

▲ better than bloodparse, ▼ worse; no mark: the difference may be chance (95% range over pages). bpdf by sn41lz has 0.0 for
tables because it writes none, as its README says.

## Scans
Pages with fewer than 50 letters in the file. Only bloodparse and LiteParse have OCR.

| What | Pages | bloodparse | LiteParse | pdfblood | bloody-markitdown | bpdf (sn41lz) | bpdf (aligunesv) | bloodparse, no OCR | LiteParse, no OCR |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| olmocr/old scans | 98 | 10.1 | 10.1 | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ |
| olmocr/old scans order | 83 | 6.9 | 6.9 | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ |
| olmocr/order | 11 | 12.6 | 12.6 | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ |
| olmocr/table cells | 15 | 28.6 | 28.6 | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ |
| olmocr/tiny print | 23 | 48.0 | 48.0 | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ |
| parsebench/order | 101 | 14.1 | 14.1 | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ | 0.0 ▼ |
| parsebench/words | 108 | 70.6 | 70.6 | 5.1 ▼ | 4.6 ▼ | 5.1 ▼ | 4.9 ▼ | 4.9 ▼ | 4.9 ▼ |

## What this says
- **bloodparse finds the most words** in both sets that score them. With OCR off it is about level with pdfblood.
- **bloodparse and LiteParse score the same** in every row. Their output differs on 13 of the pages.
- **Tables are split.** bloodparse is well ahead on the 42 pages of opendataloader-bench, and well behind pdfblood on the 496
  of ParseBench (insurance, finance and government) and the 173 of olmOCR-bench.
- **pdfblood keeps passages whole and in order more often** in all three sets.
- **Old scans are read badly:** a tenth of the passages asked for are found. Many of these pages are handwritten.

### Where bloodparse loses
1. **Rows of a table squashed into one cell**, such as `| MD TX WV | A A A | 1 38 1 |` for three rows. On 78 of ParseBench's
   503 table pages it gives less than 60% of the rows, and on 22 no table at all. Those 100 pages are about half of
   what it is behind pdfblood there. Examples: `SERFF_TX_random_pages 1_page503`, `BRWS-134565917_page1171`,
   `blackrock-funds-i-icav-annual-report-2022_page25`.
2. **OCR in place of text that was already good.** Scans often come with invisible text from an earlier OCR. By default that is
   read again, by Tesseract. With `--no-ocr`, tiny print goes from 48 to 73, and the order in olmOCR-bench from 76 to 81.
   `--dpi 300` hardly helps. But the old text isn't always better: on 53 such pages of ParseBench, reading again raised
   the score for words from 66 to 75, though the order got worse. So a rule that picks the better of the two would gain most.
3. **Columns close together read straight across**, so that sentences of two columns mix. Examples: `text_multicolumns__1815`,
   `text_multicolumns__encar`, `text_multicolumns__long2cols`.

## How it is scored
- **words**: the F1 score of the words on the page, wherever they are. Missing, wrong, joined and made-up words all cost.
- **order**: of pairs of passages where one comes first, the share in the right order, each passage in one piece. So a passage
  mixed with another column counts as wrong. For opendataloader-bench, which has whole pages as answers: how much of the
  words found is in the order of the answer.
- **tables**: the F1 score of pairs of neighbouring cells, across and down, as in the ICDAR 2013 table competition.
- **table cells**: of questions such as "what is above 4.11", the share with the right answer.
- **scans** and **tiny print**: of passages asked for, the share found.

Style doesn't count: Markdown and HTML marks, upper and lower case, kinds of quotes and dashes, line breaks, words split at the
end of a line, and whether a merged cell is repeated or left empty are taken away from both sides first.
`scripts/accuracy_test.py` tests that. Speed is in [BENCHMARKS.md](../BENCHMARKS.md).

**Checked against the test sets' own scoring.** olmOCR-bench's tests put bloodparse, pdfblood, bloody-markitdown and the two bpdf
in the same order for reading order and tables. What they count as right, ours do too, but for tiny print, where they pass
nearly every passage when a program gives only a line break, as some do for scans. That is why ours are used. Theirs
are a little stricter: of 2,346 answers, ours count 120 to 160 more as right,
mostly for hyphens, quotes and headings of merged cells. ParseBench's two table scores, on every fourth page, are 67 and 24 for
bloodparse and 79 and 48 for pdfblood, where ours are 72 and 87.

## The test sets
None of their files are in this repository. The script fetches them (about 1.5 GB on disk), at fixed versions.

| Set | Licence | Used here | Answers made by |
|---|---|---|---|
| [ParseBench](https://huggingface.co/datasets/llamaindex/ParseBench) | Apache-2.0 | text and tables | an AI model, corrected by people |
| [olmOCR-bench](https://huggingface.co/datasets/allenai/olmOCR-bench) | ODC-BY 1.0 | columns, tables, old scans, tiny print | AI models and people |
| [opendataloader-bench](https://github.com/opendataloader-project/opendataloader-bench) | Apache-2.0 | all 200 pages | based on DP-Bench by Upstage |

## What to keep in mind
- **Some programs were tuned on these sets.** ParseBench is by LlamaIndex, who also make LiteParse. LiteParse's README gives its
  scores on all three sets, its changes are tried on olmOCR-bench and on ParseBench-2, the next version of ParseBench, and
  comments in its code name pages of ParseBench and opendataloader-bench that a rule was made for. bloodparse is a port of it,
  so it has those rules too. pdfblood says it fitted its rules for headings on opendataloader-bench and others; headings
  aren't scored here. We don't know of tuning in the rest.
- The answers have mistakes, so 100 can't be reached. On ParseBench's 389 pages with text in the file, 19% of the
  pairs of passages come out right with none of the six programs.
- Each file is one page, so what helps over many pages, such as finding running headers, isn't tested. Leaving out headers
  and footers, as bloodparse and LiteParse do, can cost words.
- Not used: formulas, charts, headings, bold text, and olmOCR-bench's test that headers and footers are left out, which is a
  matter of taste.

## Run it
It needs `./bp`, Python 3.10, Git and Git LFS. With OCR the first run takes about ten minutes, later ones a minute.

```sh
scripts/accuracy.py --work ../accuracy
scripts/accuracy.py --work ../accuracy --tool "pdfblood=/path/to/pdfblood markdown {pdf}"
scripts/accuracy.py --work ../accuracy --tool "pdfblood=/path/to/pdfblood markdown {pdf}" --worst parsebench/tables
```

Any command that prints Markdown or plain text for one PDF can be a `--tool`. The last line lists the pages where bloodparse is
furthest behind. The versions scored above, all run with their default options:

| Program | Version | Command |
|---|---|---|
| bloodparse | 654bd2c, a port of LiteParse 2.26.0 | `bp parse -q --format markdown --image-mode off FILE` |
| [LiteParse](https://github.com/run-llama/liteparse) | 2.26.0 (4ba3c65), with Tesseract | `lit parse -q --format markdown --image-mode off FILE` |
| [pdfblood](https://github.com/ohernandezdev/pdfblood) | 0.2.0 (b5028ae) | `pdfblood markdown FILE` |
| [bloody-markitdown](https://github.com/pcstyleorg/bloody-markitdown) | 0.3.3 (b9c0376) | `bloody-markitdown FILE` |
| [bpdf by sn41lz](https://github.com/sn41lz/bpdf) | 0.1.0 (129f267) | `bpdf md FILE` |
| [bpdf by aligunesv](https://github.com/aligunesv/bpdf) | 0.1.0 (1c0a93a) | `bpdf FILE` |

A page on which a program fails counts as empty: 7 for bloody-markitdown, and 248 for bpdf by aligunesv, nearly all scans, which
it refuses.
