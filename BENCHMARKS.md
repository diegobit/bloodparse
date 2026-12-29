# bloodparse against LiteParse and the other readers written in Blood

<p><img src="docs/images/frontier-set-aside.svg" width="100%" alt="Three plots of score against time a page, for words found, reading order and tables, on the pages set aside while bloodparse's rules were made. The table under 'Speed against accuracy' has every number."></p>

There is the same plot [for all pages of the tests](docs/images/frontier.svg). Every number follows.

<!-- table: written by scripts/benchmark_results.py -->
Intel(R) Xeon(R) Processor @ 2.10GHz, 4 cores, Linux x86_64, 2026-12-29. bloodparse at beb2ca5, Blood 0.0.26. OCR off but for the scans and the accuracy. 20 rounds, and a quarter as many for real scans and with LibreOffice. In time bloodparse differed from itself by 2.5% in the usual row and 6.3% in the worst, in memory by 0.4% and 1.4%. Rust 1.100.1, LibreOffice 24.2.7.2.

| Program | Version | Commit | Written in | Reads |
| :--- | :--- | :--- | :--- | :--- |
| [bloodparse](https://github.com/doug-andrade/bloodparse) | 0.1.0 | beb2ca5 | Blood 0.0.26 | PDF, Office, pictures, scans |
| [LiteParse](https://github.com/run-llama/liteparse) | 2.26.0 | 4ba3c65 | Rust 1.100.1 | PDF, Office with LibreOffice, pictures, scans |
| [pdfblood](https://github.com/ohernandezdev/pdfblood) | 0.3.1 | 5ad22ab | Blood 0.0.26 | PDF |
| [bloodling](https://github.com/Mamdouh66/bloodling) | 0.1.0-beta.2 | 4cb65cc | Blood 0.0.25 | Office, web pages, mail |
| [bloody-markitdown](https://github.com/pcstyleorg/bloody-markitdown) | 0.3.3 | 0ac8663 | Blood 0.0.25 | PDF, Office, web pages, mail |
| [bpdf (sn41lz)](https://github.com/sn41lz/bpdf) | 0.1.0 | 129f267 | Blood 0.0.23 | PDF |
| [bpdf (aligunesv)](https://github.com/aligunesv/bpdf) | 0.1.0 | 1c0a93a | Blood 0.0.26 | PDF |
| [blooddoc](https://github.com/IAmUnbounded/blooddoc) | 0.1.0 | bac3dba | Blood 0.0.26 | PDF, Office, EPUB, web pages |

bloodling 0.1.0-beta.3 came out on the day of these measurements and reads PDFs, scans and pictures too, best with Docling's models, a download of 450 MB. It wasn't measured: these are the numbers of beta.2, which reads none of them.

### Speed on PDFs
Whole runs of the programs, from start to exit, without OCR. bloodparse and LiteParse get the same options. LiteParse uses PDFium. bloodparse uses a reader of its own, and the same PDFium for what that one can't read. The other programs read PDFs with code of their own, so their output differs, also in how much of the page they work out.

| Test | bloodparse | LiteParse | pdfblood | bloody-markitdown | bpdf (sn41lz) | bpdf (aligunesv) | blooddoc | Best |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| One-page PDF to text, start to finish | 4.2 ms | 10.2 ms | 4.0 ms | – | 1.6 ms | – | – | bpdf (sn41lz), by 2.7× over bloodparse |
| One-page PDF to Markdown, start to finish | 4.2 ms | 10.1 ms | 3.9 ms | 3.0 ms | 1.4 ms | 1.8 ms | 1.5 ms | Tie: bpdf (sn41lz), blooddoc |
| Apple 10-K, 121 pages, to text | 54 ms† | 388 ms | 154 ms | – | 40 ms | – | – | bpdf (sn41lz), by 20% over bloodparse |
| Apple 10-K, 121 pages, to JSON | 61 ms† | 405 ms | – | – | – | – | – | 🩸 bloodparse, by 7.0× |
| Apple 10-K, 121 pages, to Markdown | 99 ms† | 510 ms | 224 ms | 56 ms† | 40 ms | 91 ms | 31 ms | blooddoc, by 3.2× over bloodparse |
| 11 documents to Markdown, 576 pages, one after another | 1.2 s† | 4.7 s | 1.3 s | 436 ms\*† | 347 ms | 674 ms | 311 ms | blooddoc, by 3.9× over bloodparse |
| 11 documents to Markdown, 576 pages, in one run | 1.2 s† | 4.4 s | 555 ms† | – | – | – | 171 ms† | blooddoc, by 6.8× over bloodparse |
| 64 MB PDF full of pictures, to text | 29 ms† | 32 ms | 31 ms | – | 32 ms | – | – | Tie: bloodparse, pdfblood, bpdf (sn41lz) |
| 20 pages to PNG pictures | 341 ms | 453 ms | – | – | – | – | – | 🩸 bloodparse, by 30% |

pdfblood ended with an error in "11 documents to Markdown, 576 pages, one after another", for 1 of the runs it takes, but gave text.

pdfblood ended with an error in "11 documents to Markdown, 576 pages, in one run", for 1 of the runs it takes, but gave text.

† It kept more than one of the 4 cores busy, which a program that uses one can't do. 'Processor time' below has what all cores did together.

\* It gives under 80% of the words, so its result says little and can't win.

### Speed on scans
OCR is Tesseract in bloodparse and LiteParse, in the same version, with the same language file, resolution and workers, and it takes most of the time. The other programs have no OCR: of scans with old invisible text they copy that text, which takes no time, while LiteParse reads the page again and bloodparse keeps the old text where it is good.

| Test | bloodparse | LiteParse | pdfblood | bloody-markitdown | bpdf (sn41lz) | bpdf (aligunesv) | blooddoc | Best |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| Reading a clean scan with OCR, 6 pages | 3.5 s† | 7.1 s† | – | – | – | – | – | 🩸 bloodparse, by 2.0× |
| Reading 5 real scans with OCR, a page each | 9.1 s† | 21.2 s | – | – | – | – | – | 🩸 bloodparse, by 2.5× |
| 5 real scans with old invisible text, a page each | 4.0 s† | 30.9 s | 54 ms | 23 ms | 11.6 ms | 12.9 ms | 11.1 ms | Tie: blooddoc, bpdf (sn41lz), bpdf (aligunesv) |

† It kept more than one of the 4 cores busy, which a program that uses one can't do. 'Processor time' below has what all cores did together.

### Speed on Office files
LiteParse has LibreOffice turn the file into a PDF, which starts anew each time, so this compares two ways of working more than two programs. Small files show mostly how fast a program starts: leads under 15% there changed from machine to machine and are shown as ties.

| Test | bloodparse | LiteParse | bloodling | bloody-markitdown | blooddoc | Best |
| :--- | ---: | ---: | ---: | ---: | ---: | :--- |
| 10 small Word files, one after another | 23 ms | 5.7 s | 27 ms | 27 ms | 16.6 ms | blooddoc, by 38% over bloodparse |
| 10 small Excel files, one after another | 21 ms | 5.7 s | 21 ms | 29 ms | 14.7 ms | blooddoc, by 36% over bloodparse |
| 10 small PowerPoint files, one after another | 26 ms | 11.9 s | 33 ms | 38 ms† | 16.4 ms | blooddoc, by 1.6× over bloodparse |
| Word file with 3,000 paragraphs and 100 tables | 9.9 ms | 5.4 s | 11.4 ms | 19.6 ms† | 8.8 ms | Tie: blooddoc, bloodparse |
| Excel file with 60,000 rows | 78 ms | 13.2 s | 109 ms | 210 ms† | 134 ms | 🩸 bloodparse, by 41% |
| PowerPoint file with 300 slides | 7.2 ms | 2.1 s | 8.4 ms | 9.2 ms† | 4.4 ms | blooddoc, by 1.7× over bloodparse |

† It kept more than one of the 4 cores busy, which a program that uses one can't do. 'Processor time' below has what all cores did together.

### Memory and size
The highest use of memory of a run, by the system's count. For several files it is the one that took most. bloodparse and LiteParse also need PDFium, a library of about 8 MB, which the size leaves out. The others need no such library.

| Test | bloodparse | LiteParse | pdfblood | bloodling | bloody-markitdown | bpdf (sn41lz) | bpdf (aligunesv) | blooddoc | Best |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| Peak memory: One-page PDF to text | 8.1 MiB | 22.1 MiB | 6.9 MiB | – | – | 2.5 MiB | – | – | bpdf (sn41lz), by 3.1× over bloodparse |
| Peak memory: One-page PDF to Markdown | 8.1 MiB | 22.3 MiB | 7.3 MiB | – | 10.8 MiB | 2.6 MiB | 2.3 MiB | 3.0 MiB | bpdf (aligunesv), by 3.5× over bloodparse |
| Peak memory: Apple 10-K, 121 pages, to text | 17.7 MiB | 42.0 MiB | 11.4 MiB | – | – | 5.6 MiB | – | – | bpdf (sn41lz), by 3.2× over bloodparse |
| Peak memory: Apple 10-K, 121 pages, to JSON | 24.2 MiB | 47.6 MiB | – | – | – | – | – | – | 🩸 bloodparse, by 2.0× |
| Peak memory: Apple 10-K, 121 pages, to Markdown | 29.5 MiB | 52.2 MiB | 13.5 MiB | – | 31.8 MiB | 5.6 MiB | 6.2 MiB | 6.3 MiB | bpdf (sn41lz), by 5.3× over bloodparse |
| Peak memory: 11 documents to Markdown, 576 pages, one after another | 89.7 MiB | 96.7 MiB | 30.5 MiB | – | 128.3 MiB\* | 19.4 MiB | 18.5 MiB | 19.1 MiB | bpdf (aligunesv), by 4.8× over bloodparse |
| Peak memory: 11 documents to Markdown, 576 pages, in one run | 99.3 MiB | 100.1 MiB | 56.1 MiB | – | – | – | – | 32.9 MiB | blooddoc, by 3.0× over bloodparse |
| Peak memory: 64 MB PDF full of pictures, to text | 18.8 MiB | 28.7 MiB | 67.1 MiB | – | – | 63.4 MiB | – | – | 🩸 bloodparse, by 1.5× |
| Peak memory: 20 pages to PNG pictures | 67.9 MiB | 74.0 MiB | – | – | – | – | – | – | 🩸 bloodparse, by 9% |
| Peak memory: Reading a clean scan with OCR, 6 pages | 155.7 MiB | 212.6 MiB | – | – | – | – | – | – | 🩸 bloodparse, by 37% |
| Peak memory: Reading 5 real scans with OCR, a page each | 172.7 MiB | 188.3 MiB | – | – | – | – | – | – | 🩸 bloodparse, by 9% |
| Peak memory: 5 real scans with old invisible text, a page each | 102.1 MiB | 118.3 MiB | 12.3 MiB | – | 12.7 MiB | 3.2 MiB | 2.8 MiB | 3.5 MiB | bpdf (aligunesv), by 36× over bloodparse |
| Peak memory: 10 small Word files, one after another | 6.5 MiB | 219.0 MiB | – | 10.1 MiB | 12.6 MiB | – | – | 4.6 MiB | blooddoc, by 40% over bloodparse |
| Peak memory: 10 small Excel files, one after another | 7.1 MiB | 250.5 MiB | – | 8.3 MiB | 10.9 MiB | – | – | 3.1 MiB | blooddoc, by 2.3× over bloodparse |
| Peak memory: 10 small PowerPoint files, one after another | 7.6 MiB | 452.4 MiB | – | 9.5 MiB | 14.4 MiB | – | – | 4.4 MiB | blooddoc, by 1.7× over bloodparse |
| Peak memory: Word file with 3,000 paragraphs and 100 tables | 7.8 MiB | 261.1 MiB | – | 16.7 MiB | 24.7 MiB | – | – | 7.4 MiB | blooddoc, by 5% over bloodparse |
| Peak memory: Excel file with 60,000 rows | 29.6 MiB | 352.0 MiB | – | 52.2 MiB | 47.1 MiB | – | – | 42.4 MiB | 🩸 bloodparse, by 43% |
| Peak memory: PowerPoint file with 300 slides | 6.2 MiB | 348.0 MiB | – | 9.3 MiB | 12.1 MiB | – | – | 4.4 MiB | blooddoc, by 40% over bloodparse |
| Program size, without PDFium | 18.2 MiB | 21.8 MiB | 7.5 MiB | 6.4 MiB | 12.0 MiB | 0.8 MiB | 0.6 MiB | 1.2 MiB | bpdf (aligunesv), by 33× over bloodparse |

\* It gives under 80% of the words, so its result says little and can't win.

### Build time
Not like for like: each program has other parts and packages. They are built as 'How each was built' below says. PDFium, Tesseract and resvg are built beforehand for bloodparse, PDFium and Tesseract for LiteParse, and a C library for pdfblood. bloody-markitdown's recipe builds its program, runs it for a profile and builds two programs again.

| Test | bloodparse | LiteParse | pdfblood | bloodling | bloody-markitdown | bpdf (sn41lz) | bpdf (aligunesv) | blooddoc | Best |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| Fresh development build | 23.5 s | 102.2 s | – | – | – | – | – | – | 🩸 bloodparse, by 4.4× |
| Development build after a change to a shared constant | 4.0 s | 4.7 s | – | – | – | – | – | – | 🩸 bloodparse, by 19% |
| Development build after a change inside a function | 2.2 s | 4.8 s | – | – | – | – | – | – | 🩸 bloodparse, by 2.2× |
| Fresh release build | 120.5 s | 222.9 s | 49.4 s | 38.8 s | 159.3 s | 4.7 s | 2.5 s | 11.2 s | bpdf (aligunesv), by 49× over bloodparse |
| Release build after a change to a shared constant | 75.5 s | 54.4 s | – | – | – | – | – | – | Unclear: LiteParse, bloodparse |
| Release build after a change inside a function | 6.1 s | 54.2 s | – | – | – | – | – | – | 🩸 bloodparse, by 8.7× |

### Accuracy
Scores from 0 to 100 on public test sets, with default options, so with OCR for bloodparse and LiteParse. LiteParse was partly tuned on these sets, and bloodparse is a port of it. bloodparse's own rules for tables and reading order were made on 60% of these pages. The table of speed against accuracy has the other 40% apart. docs/accuracy.md has the details.

| Test | bloodparse | LiteParse | pdfblood | bloody-markitdown | bpdf (sn41lz) | bpdf (aligunesv) | blooddoc | Best |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| olmOCR-bench, reading order, 220 pages with text | 88.6 | 75.5 | 85.3 | 58.6 | 83.4 | 10.4 | 35.6 | 🩸 bloodparse, by 3.2 points |
| olmOCR-bench, table cells, 173 pages with text | 79.3 | 59.8 | 71.7 | 26.4 | 0.0 | 16.1 | 17.0 | 🩸 bloodparse, by 7.6 points |
| olmOCR-bench, tiny print, 39 pages with text | 96.0 | 48.0 | 70.4 | 65.3 | 96.4 | 30.1 | 53.1 | Tie: bloodparse, bpdf (sn41lz) |
| opendataloader-bench, reading order, 199 pages with text | 98.5 | 97.3 | 99.0 | 93.4 | 94.5 | 68.0 | 66.1 | Tie: bloodparse, pdfblood |
| opendataloader-bench, tables, 42 pages with text | 86.3 | 79.4 | 75.3 | 34.2 | 0.0 | 15.4 | 12.8 | Tie: bloodparse, pdfblood |
| opendataloader-bench, words found, 199 pages with text | 97.4 | 97.3 | 96.4 | 91.2 | 95.7 | 66.1 | 52.6 | Tie: bloodparse, LiteParse |
| ParseBench, reading order, 389 pages with text | 78.0 | 71.3 | 76.4 | 67.8 | 74.7 | 51.2 | 45.7 | Tie: bloodparse, pdfblood |
| ParseBench, tables, 496 pages with text | 87.7 | 73.4 | 86.6 | 28.7 | 0.0 | 28.5 | 31.1 | Tie: bloodparse, pdfblood |
| ParseBench, words found, 398 pages with text | 88.9 | 88.0 | 84.7 | 82.5 | 83.8 | 80.0 | 77.2 | 🩸 bloodparse, by 0.9 points |
| olmOCR-bench, old scans, 98 scans | 15.6 | 10.1 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 🩸 bloodparse, by 5.5 points |
| olmOCR-bench, old scans, order, 83 scans | 13.7 | 6.9 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 🩸 bloodparse, by 6.7 points |
| olmOCR-bench, reading order, 11 scans | 27.4 | 12.6 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 🩸 bloodparse, by 14.8 points |
| olmOCR-bench, table cells, 15 scans | 35.9 | 28.6 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | Tie: bloodparse, LiteParse |
| olmOCR-bench, tiny print, 23 scans | 57.8 | 48.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 🩸 bloodparse, by 9.8 points |
| ParseBench, reading order, 101 scans | 25.2 | 14.1 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 🩸 bloodparse, by 11.1 points |
| ParseBench, words found, 108 scans | 70.8 | 70.6 | 5.1 | 4.6 | 5.1 | 4.9 | 4.8 | 🩸 bloodparse, by 0.2 points |

Pages that a program ended on with an error count as 0: 7 for bloody-markitdown, 248 for bpdf (aligunesv), 97 for blooddoc. Scans are among them. Of these, 97 for blooddoc hadn't ended after a minute and were stopped.

### Processor time
The time that all processor cores together were busy, for the same runs. This machine has 4 cores, and all programs could use all of them. One that spreads its work over several is done sooner, but spares no work: this table shows the work, and in brackets how many cores were busy on average where that is 1.2 or more.

| Test | bloodparse | LiteParse | pdfblood | bloodling | bloody-markitdown | bpdf (sn41lz) | bpdf (aligunesv) | blooddoc | Least |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| One-page PDF to text, start to finish | 4.9 ms | 10.7 ms | 4.3 ms | – | – | 1.5 ms | – | – | bpdf (sn41lz) |
| One-page PDF to Markdown, start to finish | 4.8 ms | 10.8 ms | 4.1 ms | – | 2.8 ms | 1.4 ms | 1.6 ms | 1.4 ms | Tie: bpdf (sn41lz), blooddoc |
| Apple 10-K, 121 pages, to text | 112 ms (2.1 cores) | 388 ms | 158 ms | – | – | 40 ms | – | – | bpdf (sn41lz) |
| Apple 10-K, 121 pages, to JSON | 119 ms (2.0 cores) | 404 ms | – | – | – | – | – | – | bloodparse |
| Apple 10-K, 121 pages, to Markdown | 263 ms (2.7 cores) | 510 ms | 228 ms | – | 171 ms (3.1 cores) | 40 ms | 91 ms | 31 ms | blooddoc |
| 11 documents to Markdown, 576 pages, one after another | 2.3 s (1.9 cores) | 4.7 s | 1.3 s | – | 1.1 s\* (2.4 cores) | 344 ms | 672 ms | 309 ms | blooddoc |
| 11 documents to Markdown, 576 pages, in one run | 2.2 s (1.9 cores) | 4.3 s | 1.5 s (2.6 cores) | – | – | – | – | 291 ms (1.7 cores) | blooddoc |
| 64 MB PDF full of pictures, to text | 37 ms (1.3 cores) | 32 ms | 31 ms | – | – | 32 ms | – | – | Unclear: pdfblood, bpdf (sn41lz), LiteParse |
| 20 pages to PNG pictures | 340 ms | 451 ms | – | – | – | – | – | – | bloodparse |
| Reading a clean scan with OCR, 6 pages | 9.8 s (2.8 cores) | 18.5 s (2.6 cores) | – | – | – | – | – | – | bloodparse |
| Reading 5 real scans with OCR, a page each | 13.7 s (1.5 cores) | 21.2 s | – | – | – | – | – | – | bloodparse |
| 5 real scans with old invisible text, a page each | 5.8 s (1.5 cores) | 30.8 s | 56 ms | – | 23 ms | 11.1 ms | 12.3 ms | 10.2 ms | Tie: blooddoc, bpdf (sn41lz), bpdf (aligunesv) |
| 10 small Word files, one after another | 21 ms | 5.5 s | – | 25 ms | 28 ms | – | – | 15.5 ms | blooddoc |
| 10 small Excel files, one after another | 19.1 ms | 5.5 s | – | 19.9 ms | 27 ms | – | – | 13.4 ms | blooddoc |
| 10 small PowerPoint files, one after another | 25 ms | 11.8 s | – | 32 ms | 47 ms (1.2 cores) | – | – | 15.1 ms | blooddoc |
| Word file with 3,000 paragraphs and 100 tables | 9.7 ms | 5.4 s | – | 11.3 ms | 28 ms (1.4 cores) | – | – | 8.6 ms | Tie: blooddoc, bloodparse |
| Excel file with 60,000 rows | 78 ms | 13.7 s | – | 108 ms | 273 ms (1.3 cores) | – | – | 133 ms | bloodparse |
| PowerPoint file with 300 slides | 6.9 ms | 2.1 s | – | 8.1 ms | 19.8 ms (2.1 cores) | – | – | 4.3 ms | blooddoc |

\* It gives under 80% of the words, so its result says little and can't win.

### Speed against accuracy, on the same pages
Score, and time a page to Markdown, start to finish. The last column names the programs that are both faster and more accurate than bloodparse. Set aside are the pages that weren't looked at when bloodparse's own rules were made, so they are the fairer test. pdfblood ran both as its release and as a plain build of its source, and each row has its better time. Times with OCR come from 120 of the pages. Pages that a program didn't end on within a minute score 0, and its time leaves them out, so it is better than what a user sees.

| Test | Pages | bloodparse, no OCR | bloodparse, OCR | LiteParse, no OCR | LiteParse, OCR | pdfblood | bloody-markitdown | bpdf (sn41lz) | bpdf (aligunesv) | blooddoc | Faster and more accurate |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| olmOCR-bench, reading order | 220 | 87.8, 9.2 ms | 88.6, 177 ms | 81.1, 16.5 ms | 75.5, 784 ms | 85.3, 7.0 ms | 58.6, 4.6 ms | 83.4, 2.1 ms | 10.4, 2.5 ms | 35.6, 1.9 ms | none |
| olmOCR-bench, reading order, set aside | 107 | 89.6, 8.9 ms | 89.8, 172 ms | 81.0, 15.7 ms | 78.4, 745 ms | 87.3, 7.1 ms | 62.0, 4.7 ms | 83.2, 2.1 ms | 9.4, 2.5 ms | 28.3, 2.0 ms | none |
| olmOCR-bench, table cells | 173 | 77.9, 8.7 ms | 79.3, 166 ms | 60.8, 13.9 ms | 59.8, 660 ms | 71.7, 5.8 ms | 26.4, 3.8 ms | 0.0, 1.8 ms | 16.1, 2.3 ms | 17.0, 1.8 ms | none |
| olmOCR-bench, table cells, set aside | 68 | 77.6, 8.4 ms | 77.6, 161 ms | 64.3, 13.3 ms | 61.5, 633 ms | 71.9, 5.5 ms | 29.7, 3.7 ms | 0.0, 1.8 ms | 22.8, 2.2 ms | 21.2, 1.8 ms | none |
| olmOCR-bench, tiny print | 39 | 96.0, 11.8 ms | 96.0, 227 ms | 72.8, 22 ms | 48.0, 1.0 s | 70.4, 11.8 ms | 65.3, 5.6 ms | 96.4, 2.3 ms | 30.1, 3.1 ms | 53.1, 2.2 ms | bpdf (sn41lz), but the score may be chance |
| olmOCR-bench, tiny print, set aside | 23 | 96.3, 9.0 ms | 96.3, 172 ms | 82.6, 20 ms | 40.7, 952 ms | 52.9, 12.0 ms | 70.7, 5.4 ms | 96.3, 2.1 ms | 45.6, 3.0 ms | 81.7, 2.1 ms | none |
| opendataloader-bench, reading order | 199 | 98.8, 5.9 ms | 98.5, 114 ms | 97.5, 10.3 ms | 97.3, 488 ms | 99.0, 4.1 ms | 93.4, 3.1 ms | 94.5, 1.7 ms | 68.0, 1.9 ms | 66.1, 1.6 ms | pdfblood, but the score may be chance |
| opendataloader-bench, reading order, set aside | 80 | 98.0, 6.0 ms | 97.8, 114 ms | 97.0, 10.4 ms | 96.7, 493 ms | 98.5, 4.1 ms | 91.7, 3.1 ms | 94.7, 1.7 ms | 70.0, 1.9 ms | 63.2, 1.6 ms | pdfblood, but the score may be chance |
| opendataloader-bench, tables | 42 | 84.6, 7.1 ms | 86.3, 136 ms | 77.7, 11.0 ms | 79.4, 523 ms | 75.3, 4.5 ms | 34.2, 3.1 ms | 0.0, 1.6 ms | 15.4, 2.0 ms | 12.8, 1.6 ms | none |
| opendataloader-bench, tables, set aside | 18 | 80.4, 7.0 ms | 84.5, 134 ms | 75.3, 10.8 ms | 79.2, 510 ms | 71.2, 4.1 ms | 29.9, 3.0 ms | 0.0, 1.6 ms | 18.7, 1.9 ms | 13.8, 1.6 ms | none |
| opendataloader-bench, words found | 199 | 96.0, 5.9 ms | 97.4, 114 ms | 95.9, 10.3 ms | 97.3, 488 ms | 96.4, 4.1 ms | 91.2, 3.1 ms | 95.7, 1.7 ms | 66.1, 1.9 ms | 52.6, 1.6 ms | pdfblood (than without OCR) |
| opendataloader-bench, words found, set aside | 80 | 95.9, 6.0 ms | 97.4, 114 ms | 95.8, 10.4 ms | 97.4, 493 ms | 96.3, 4.1 ms | 90.3, 3.1 ms | 95.6, 1.7 ms | 66.2, 1.9 ms | 49.7, 1.6 ms | pdfblood (than without OCR), but the score may be chance |
| ParseBench, reading order | 389 | 76.0, 7.9 ms | 78.0, 152 ms | 72.8, 13.7 ms | 71.3, 652 ms | 76.4, 6.2 ms | 67.8, 4.8 ms | 74.7, 1.9 ms | 51.2, 2.7 ms | 45.7, 1.9 ms | pdfblood (than without OCR), but the score may be chance |
| ParseBench, reading order, set aside | 154 | 76.4, 7.8 ms | 77.4, 150 ms | 73.8, 13.4 ms | 72.4, 634 ms | 78.3, 5.9 ms | 66.5, 4.8 ms | 76.3, 1.8 ms | 53.1, 2.5 ms | 48.1, 1.8 ms | pdfblood, but the score may be chance |
| ParseBench, tables | 496 | 87.1, 10.1 ms | 87.7, 193 ms | 73.2, 15.3 ms | 73.4, 728 ms | 86.6, 6.1 ms | 28.7, 3.9 ms | 0.0, 1.7 ms | 28.5, 2.2 ms | 31.1, 1.7 ms | none |
| ParseBench, tables, set aside | 203 | 84.1, 10.0 ms | 84.0, 191 ms | 71.4, 14.5 ms | 71.4, 689 ms | 87.4, 6.0 ms | 27.6, 3.5 ms | 0.0, 1.7 ms | 23.1, 2.1 ms | 23.7, 1.6 ms | pdfblood |
| ParseBench, words found | 398 | 85.3, 7.8 ms | 88.9, 150 ms | 85.0, 13.6 ms | 88.0, 646 ms | 84.7, 6.1 ms | 82.5, 4.7 ms | 83.8, 1.9 ms | 80.0, 2.6 ms | 77.2, 1.9 ms | none |
| ParseBench, words found, set aside | 157 | 86.7, 7.8 ms | 88.8, 149 ms | 86.5, 13.3 ms | 87.5, 629 ms | 86.2, 5.8 ms | 83.7, 4.7 ms | 84.8, 1.8 ms | 80.8, 2.5 ms | 77.9, 1.8 ms | none |

In 5 of these 18 rows another program is both faster and more accurate than bloodparse, with OCR and without.

### bloodparse with PDFium for all PDFs
By default bloodparse reads PDFs with a reader of its own, and with PDFium what that one can't read. With `--pdf-reader pdfium` it uses PDFium for all. This is an option, so it is in none of the other tables. The last column has the best other program, and how it stands to bloodparse with the option.

| Test | bloodparse, default | bloodparse, `--pdf-reader pdfium` | Best other program |
| :--- | ---: | ---: | :--- |
| One-page PDF to text, start to finish | 4.2 ms | 6.9 ms | bpdf (sn41lz), 1.6 ms, 4.6× faster |
| One-page PDF to Markdown, start to finish | 4.2 ms | 7.2 ms | bpdf (sn41lz), 1.4 ms, 4.7× faster |
| Apple 10-K, 121 pages, to text | 54 ms | 222 ms | bpdf (sn41lz), 40 ms, 5.5× faster |
| Apple 10-K, 121 pages, to JSON | 61 ms | 230 ms | LiteParse, 405 ms, 1.7× slower |
| Apple 10-K, 121 pages, to Markdown | 99 ms | 284 ms | blooddoc, 31 ms, 8.9× faster |
| 11 documents to Markdown, 576 pages, one after another | 1.2 s | 2.2 s | blooddoc, 311 ms, 7.0× faster |
| 11 documents to Markdown, 576 pages, in one run | 1.2 s | 2.1 s | blooddoc, 171 ms, 12.3× faster |
| 64 MB PDF full of pictures, to text | 29 ms | 29 ms | pdfblood, 31 ms, level or unclear |
| Peak memory: One-page PDF to text | 8.1 MiB | 15.5 MiB | bpdf (sn41lz), 2.5 MiB, 6.1× less memory |
| Peak memory: One-page PDF to Markdown | 8.1 MiB | 15.7 MiB | bpdf (aligunesv), 2.3 MiB, 6.8× less memory |
| Peak memory: Apple 10-K, 121 pages, to text | 17.7 MiB | 31.7 MiB | bpdf (sn41lz), 5.6 MiB, 5.7× less memory |
| Peak memory: Apple 10-K, 121 pages, to JSON | 24.2 MiB | 36.9 MiB | LiteParse, 47.6 MiB, 29% more memory |
| Peak memory: Apple 10-K, 121 pages, to Markdown | 29.5 MiB | 46.2 MiB | bpdf (sn41lz), 5.6 MiB, 8.3× less memory |
| Peak memory: 11 documents to Markdown, 576 pages, one after another | 89.7 MiB | 90.0 MiB | bpdf (aligunesv), 18.5 MiB, 4.9× less memory |
| Peak memory: 11 documents to Markdown, 576 pages, in one run | 99.3 MiB | 97.1 MiB | blooddoc, 32.9 MiB, 2.9× less memory |
| Peak memory: 64 MB PDF full of pictures, to text | 18.8 MiB | 18.9 MiB | LiteParse, 28.7 MiB, 1.5× more memory |

Speed against accuracy, with the programs that are both faster and more accurate:

| Test | Default, no OCR | `pdfium`, no OCR | `pdfium`, OCR | Than the default | Than `pdfium` |
| :--- | ---: | ---: | ---: | :--- | :--- |
| olmOCR-bench, reading order | 87.8, 9.2 ms | 87.8, 13.2 ms | 88.6, 184 ms | none | none |
| olmOCR-bench, reading order, set aside | 89.6, 8.9 ms | 89.6, 12.6 ms | 89.8, 174 ms | none | none |
| olmOCR-bench, table cells | 77.9, 8.7 ms | 77.9, 11.9 ms | 79.3, 165 ms | none | none |
| olmOCR-bench, table cells, set aside | 77.6, 8.4 ms | 77.6, 11.4 ms | 77.6, 158 ms | none | none |
| olmOCR-bench, tiny print | 96.0, 11.8 ms | 96.0, 18.0 ms | 96.0, 250 ms | bpdf (sn41lz), but the score may be chance | bpdf (sn41lz), but the score may be chance |
| olmOCR-bench, tiny print, set aside | 96.3, 9.0 ms | 96.3, 15.1 ms | 96.3, 210 ms | none | none |
| opendataloader-bench, reading order | 98.8, 5.9 ms | 98.8, 7.9 ms | 98.5, 110 ms | pdfblood, but the score may be chance | pdfblood, but the score may be chance |
| opendataloader-bench, reading order, set aside | 98.0, 6.0 ms | 98.0, 7.8 ms | 97.8, 109 ms | pdfblood, but the score may be chance | pdfblood, but the score may be chance |
| opendataloader-bench, tables | 84.6, 7.1 ms | 84.6, 8.8 ms | 86.3, 122 ms | none | none |
| opendataloader-bench, tables, set aside | 80.4, 7.0 ms | 80.4, 8.4 ms | 84.5, 116 ms | none | none |
| opendataloader-bench, words found | 96.0, 5.9 ms | 96.0, 7.9 ms | 97.4, 110 ms | pdfblood (than without OCR) | pdfblood (than without OCR) |
| opendataloader-bench, words found, set aside | 95.9, 6.0 ms | 95.9, 7.8 ms | 97.4, 109 ms | pdfblood (than without OCR), but the score may be chance | pdfblood (than without OCR), but the score may be chance |
| ParseBench, reading order | 76.0, 7.9 ms | 76.0, 11.0 ms | 78.0, 153 ms | pdfblood (than without OCR), but the score may be chance | pdfblood (than without OCR), but the score may be chance |
| ParseBench, reading order, set aside | 76.4, 7.8 ms | 76.4, 10.7 ms | 77.4, 149 ms | pdfblood, but the score may be chance | pdfblood, but the score may be chance |
| ParseBench, tables | 87.1, 10.1 ms | 87.1, 12.6 ms | 87.7, 174 ms | none | none |
| ParseBench, tables, set aside | 84.1, 10.0 ms | 84.1, 12.4 ms | 84.0, 171 ms | pdfblood | pdfblood |
| ParseBench, words found | 85.3, 7.8 ms | 85.3, 10.9 ms | 88.9, 151 ms | none | none |
| ParseBench, words found, set aside | 86.7, 7.8 ms | 86.7, 10.6 ms | 88.8, 147 ms | none | none |

Another program is both faster and more accurate, with OCR and without, in 5 of these 18 rows for the default and in 5 for `pdfium`.

Is its output the same as the default's?

- 1,569 of 1,569 outputs of the files timed here and the 510 contracts of CUAD, to text, JSON and Markdown are the same, byte for byte.
- 1,788 of 1,788 outputs of the pages of the accuracy test with OCR, to Markdown are the same, byte for byte.
- 1,788 of 1,788 outputs of the pages of the accuracy test without OCR, to Markdown are the same, byte for byte.

### How each was built
- bloodparse: Like its release (`scripts/build_release.sh`), with link-time optimization.
- LiteParse: `cargo build --release -p liteparse`, as in its release workflow, so without settings for this processor.
- pdfblood: Like its release (package.sh): static with musl and its own cache for memory, for any x86-64 processor. musl is built beforehand.
- bloodling: With the options of its release (release.sh), so for any x86-64 processor, but on this system instead of Ubuntu 20.04.
- bloody-markitdown: Like its release (release.sh), with a profile of an earlier run, but on this system instead of an older one.
- bpdf (sn41lz): `blood build --release`, as its README says. It has no releases.
- bpdf (aligunesv): `blood build`, as its README says, which builds a release. It has no releases.
- blooddoc: `blood build --opt 3 --lto thin`, as its README says. It has no releases.

### Is the work the same?
- Of the 41 outputs compared for the files timed here, 13 equal LiteParse's, byte for byte.
  - `1207.7214v2.pdf` to text: 95% of LiteParse's lines and 99.0% of its words are the same.
  - `1512.03385v1.pdf` to text: 93% of LiteParse's lines and 100.0% of its words are the same.
  - `1810.04805v2.pdf` to text: 94% of LiteParse's lines and 100.0% of its words are the same.
  - `2005.14165v4.pdf` to text: 98% of LiteParse's lines and 99.7% of its words are the same.
  - `2203.02155v1.pdf` to text: 100% of LiteParse's lines and 100.0% of its words are the same.
  - `2303.08774v6.pdf` to text: 100% of LiteParse's lines and 99.9% of its words are the same.
  - `2307.09288v2.pdf` to text: 100% of LiteParse's lines and 100.0% of its words are the same.
  - `math_0211159v1.pdf` to text: 97% of LiteParse's lines and 99.9% of its words are the same.
  - `1207.7214v2.pdf` to json: 100% of LiteParse's lines and 99.6% of its words are the same.
  - `1512.03385v1.pdf` to json: 100% of LiteParse's lines and 100.0% of its words are the same.
  - `1810.04805v2.pdf` to json: 100% of LiteParse's lines and 99.9% of its words are the same.
  - `2005.14165v4.pdf` to json: 100% of LiteParse's lines and 99.8% of its words are the same.
  - `2203.02155v1.pdf` to json: 100% of LiteParse's lines and 100.0% of its words are the same.
  - `2303.08774v6.pdf` to json: 100% of LiteParse's lines and 99.9% of its words are the same.
  - `2307.09288v2.pdf` to json: 100% of LiteParse's lines and 100.0% of its words are the same.
  - `math_0211159v1.pdf` to json: 100% of LiteParse's lines and 99.8% of its words are the same.
  - `1207.7214v2.pdf` to markdown: 81% of LiteParse's lines and 99.0% of its words are the same.
  - `1412.6980v9.pdf` to markdown: 95% of LiteParse's lines and 100.0% of its words are the same.
  - `1512.03385v1.pdf` to markdown: 73% of LiteParse's lines and 99.8% of its words are the same.
  - `1706.03762v7.pdf` to markdown: 91% of LiteParse's lines and 100.0% of its words are the same.
  - `1810.04805v2.pdf` to markdown: 85% of LiteParse's lines and 99.9% of its words are the same.
  - `2005.14165v4.pdf` to markdown: 60% of LiteParse's lines and 99.7% of its words are the same.
  - `2203.02155v1.pdf` to markdown: 77% of LiteParse's lines and 100.0% of its words are the same.
  - `2303.08774v6.pdf` to markdown: 91% of LiteParse's lines and 99.9% of its words are the same.
  - `2307.09288v2.pdf` to markdown: 70% of LiteParse's lines and 99.6% of its words are the same.
  - `apple-10k-2024.pdf` to markdown: 89% of LiteParse's lines and 100.0% of its words are the same.
  - `math_0211159v1.pdf` to markdown: 99% of LiteParse's lines and 99.9% of its words are the same.
  - `scan.pdf` to ocr: 54% of LiteParse's lines and 100.0% of its words are the same.
- On the 510 contracts of CUAD, 9,348 pages: 484 are equal in text, 484 are equal in json, 155 are equal in markdown.
- Why they differ: bloodparse reads accents and other letters that LiteParse loses, and has steps of its own that keep columns apart. That is extra work, and its time is in the numbers.
- Why they differ: bloodparse puts the space back between the number of a clause and its text, which LiteParse leaves out ("2.1Term").
- Why they differ: bloodparse looks for tables of numbers on the whole page first, and reads their rows and columns better. It also tells contracts typed in an even-width font from code, keeps columns apart with steps of its own, and reads accents and other letters that LiteParse loses. All of this is extra work, and its time is in the numbers.
- Why they differ: bloodparse joins the words that Tesseract finds to lines before it lays out the page, and LiteParse takes gaps between them for columns at times.
- Office files aren't compared: bloodparse reads them itself, and LiteParse has LibreOffice turn them into a PDF first.
<!-- end of table -->

## How to read it
- **What is compared.** [LiteParse](https://github.com/run-llama/liteparse) 2.26.0 is the program that bloodparse is a port of. The others are the document
  readers written in Blood that we know of. Each gets only the kinds of files it reads, and "–" means that it can't do that.
  [fang](https://github.com/husseymarcos/fang) isn't here: we haven't built it.
- **Who is best.** A lead counts if it is over 2%, more than bloodparse differed from itself in that row, and the 95% interval of the ratio,
  taken over pairs of runs, leaves out 1. With real scans, LibreOffice and builds there are too few runs for 95%: there the interval goes from the lowest ratio to the
  highest. "Tie" is a smaller gap, and "Unclear" one where the runs were too uneven to say. The "by" in a row is the median of
  the ratios of paired runs, so it can differ a little from one time divided by the other.
- **Short runs need 15%.** Where a run takes less than 10 ms, a gap says mostly how fast a program starts. Such gaps
  came out differently on two machines, so a smaller one is a tie, whoever is ahead.
- **Times are of whole runs,** from start to exit, of a program that writes to a file. "One after another" starts the program for each
  file and adds the times up. bloodparse, LiteParse and pdfblood can also take a folder in one run.
- **Several cores at once.** Times are what a person waits. Some programs spread their work over several processor cores, so they are done sooner for the same work.
  Such times are marked with †, and "Processor time" has the time that all cores together were busy. No program is held to one core.
- **They don't all give the same.** Each program decides for itself what a heading or a table is, and some do more than others. So the script counts
  the words. A program that gives fewer than 80% of a file's words can't win that row, and is marked. How well they
  read tables and order is under "Accuracy".
- **Speed against accuracy.** Every program turns the same pages with known answers into Markdown, and gets a time and a score for them. If another program is
  both faster and more accurate than bloodparse, the table names it. bloodparse and LiteParse run with OCR, which is their default, and without. The times without OCR
  are medians of three rounds on all the pages. OCR is much slower, so its time is measured on 120 of them and scaled up. LiteParse was partly tuned on these pages, which helps
  bloodparse too. [docs/accuracy.md](docs/accuracy.md) says how the scores work.
- **Pages that a program didn't end on** within a minute are listed by name in `benchmarks/measurements.json`, under `accuracy` and `endless`, so that anyone can check them.
- **`--pdf-reader pdfium`** is bloodparse with PDFium for every PDF, instead of its own reader where that one can. It is an option and not the default, so it
  has a table of its own and can't win a row. The script compares all its outputs with the default's, and the table says how many are the same.
- **OCR is off in the times of PDFs,** but on by default, in bloodparse and LiteParse. It takes time also where a document has all its text, as the program looks at each page
  and reads the pictures on some. With the default options, the 121 pages of the 10-K took bloodparse 134 ms to text and 183 ms to Markdown, and LiteParse 713 and 843 ms: medians of
  11 runs each on the same machine, measured apart from the tables, where the same runs without OCR took 49, 96, 392 and 514 ms. `--no-ocr` turns it off.
- **Each program is built as its project builds what it releases,** all on the same machine and with the version of Blood that each pins. "How each was built" above
  has the commands. So one may be linked in another way or made for older processors than the next, as that is what its users get. The choice matters: against
  a plain build of its source, pdfblood's release was 20% faster on one page and 12 to 32% slower on 121 pages when we compared the two. LiteParse's was within 2% of a build
  for newer processors and without its second OCR engine.
- A fresh build starts with packages downloaded and Tesseract built, and nothing else compiled. The other builds follow a change to the same place of the layout code
  in bloodparse and LiteParse. A named constant is the slow case for bloodparse, as Blood keeps all constants together and has to do most of the program again. A number
  inside a function is the quick one.
- It was measured on a shared cloud machine, so take small gaps lightly, and expect other numbers on other hardware.

## On a Mac
A Mac with an M2 Pro ran the same tests on the same day, with bloodparse at beb2ca5 and an older version of the scripts, without blooddoc and without LibreOffice, so without LiteParse for Office files.
The Mac was in use meanwhile. Compare the programs with each other there, and not its times with the tables above.

| Test | bloodparse | LiteParse | pdfblood | bloodling | bloody-markitdown | bpdf (sn41lz) | bpdf (aligunesv) | Best |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| One-page PDF to text, start to finish | 4.0 ms | 12.7 ms | 3.9 ms | – | – | 2.4 ms | – | bpdf (sn41lz), by 1.7× over bloodparse |
| One-page PDF to Markdown, start to finish | 4.2 ms | 12.0 ms | 4.1 ms | – | 3.1 ms | 2.1 ms | 3.1 ms | bpdf (sn41lz), by 1.9× over bloodparse |
| Apple 10-K, 121 pages, to text | 30 ms | 233 ms | 79 ms | – | – | 35 ms | – | 🩸 bloodparse, by 12% |
| Apple 10-K, 121 pages, to JSON | 35 ms | 236 ms | – | – | – | – | – | 🩸 bloodparse, by 6.8× |
| Apple 10-K, 121 pages, to Markdown | 45 ms | 302 ms | 124 ms | – | 21 ms | 35 ms | 60 ms | bloody-markitdown, by 2.1× over bloodparse |
| 11 documents to Markdown, 576 pages, one after another | 806 ms | 2.9 s | 719 ms | – | 197 ms\* | 304 ms | 436 ms | bpdf (sn41lz), by 2.7× over bloodparse |
| 11 documents to Markdown, 576 pages, in one run | 712 ms | 2.7 s | 248 ms | – | – | – | – | pdfblood, by 2.9× over bloodparse |
| 64 MB PDF full of pictures, to text | 36 ms | 39 ms | 13.0 ms | – | – | 11.3 ms | – | bpdf (sn41lz), by 3.2× over bloodparse |
| 20 pages to PNG pictures | 219 ms | 281 ms | – | – | – | – | – | 🩸 bloodparse, by 29% |
| Reading a clean scan with OCR, 6 pages | 1.3 s | 4.3 s | – | – | – | – | – | 🩸 bloodparse, by 3.3× |
| Reading 5 real scans with OCR, a page each | 4.3 s | 12.4 s | – | – | – | – | – | 🩸 bloodparse, by 2.9× |
| 5 real scans with old invisible text, a page each | 2.0 s | 18.4 s | 53 ms | – | 31 ms | 14.7 ms | 15.4 ms | Unclear: bpdf (sn41lz), bpdf (aligunesv) |
| 10 small Word files, one after another | 33 ms | – | – | 40 ms | 32 ms | – | – | Tie: bloody-markitdown, bloodparse, bloodling |
| 10 small Excel files, one after another | 33 ms | – | – | 27 ms | 34 ms | – | – | bloodling, by 20% over bloodparse |
| 10 small PowerPoint files, one after another | 36 ms | – | – | 35 ms | 37 ms | – | – | Tie: bloodling, bloodparse, bloody-markitdown |
| Word file with 3,000 paragraphs and 100 tables | 8.0 ms | – | – | 8.1 ms | 13.0 ms | – | – | Tie: bloodparse, bloodling |
| Excel file with 60,000 rows | 53 ms | – | – | 78 ms | 102 ms | – | – | 🩸 bloodparse, by 48% |
| PowerPoint file with 300 slides | 6.6 ms | – | – | 6.8 ms | 6.1 ms | – | – | Tie: bloody-markitdown, bloodparse, bloodling |

\* It gives under 80% of the words, so its result says little and can't win.

LiteParse takes 3% less memory there to draw pages and for real scans, and 10% less for a folder of documents. It also builds a release sooner, in 71 s to 90 s fresh, and in 22 s to 76 s
after a change to a shared constant. The scores are within a point of those above, and pdfblood leads on the ParseBench tables set aside there too, 87.4 to 84.2.

## Is it fair where the output differs from LiteParse's?
bloodparse began by giving what LiteParse gives, byte for byte. Now it differs on purpose in places, which [DIFFERENCES.md](DIFFERENCES.md) lists. So the script
compares every output that is timed for both, and those for 510 contracts. The tables above say how many are equal and how much the rest have in common. It
stops before timing anything if an output differs in a way that it has no reason for from DIFFERENCES.md. On a Mac one
contract more differed in text and JSON, for the same reason: 483 were equal there, and 484 on Linux.

The comparison is still fair because where bloodparse differs in a PDF, it does more work, not less: it runs steps of its own besides LiteParse's, and their time is in its
numbers. Office files are the exception. There the two work in different ways, and the row says so.

## The files
- The 11 documents are Apple's 2024 10-K, from LiteParse's repository, and 10 papers from arXiv. The one page is `fixtures/pdf/sample.pdf`.
- The clean scan is made by the script from six pages of the 10-K. The 64 MB PDF is made too, with 32 pages of random pictures.
- The real scans are pages of [olmOCR-bench](https://huggingface.co/datasets/allenai/olmOCR-bench) and
  [ParseBench](https://huggingface.co/datasets/llamaindex/ParseBench), picked by chance: five with no text, and five with the invisible text of an earlier OCR.
- The small Office files are from [Apache POI](https://github.com/apache/poi)'s tests: up to 500 KB and with at least 20 different words, picked by chance out of those that all four programs read.
  The large ones are made by the script.

## Run it again
```sh
scripts/setup.sh
export PATH="$HOME/.blood/bin:$PATH"
blood toolchain install 0.0.25 && blood toolchain install 0.0.23   # which the other programs pin
scripts/benchmark.py --newest         # is there a newer version of one of them?
scripts/benchmark.py                  # measures everything; needs cargo, clang, lld, git, git-lfs, npm, CMake and LibreOffice
scripts/benchmark_results.py          # writes the tables above
```
bloody-markitdown's recipe needs LLVM's profile library too (`libclang-rt-18-dev` on Ubuntu 24.04).
It downloads about 2 GB. `benchmarks/measurements.json` has every single measurement, and `benchmarks/results.json` the results for the README's chart and
others to read. `scripts/benchmark_results.py --help` says what is in it.

Without LibreOffice, LiteParse is left out of the Office rows. For the numbers of another machine, give both scripts a `--measurements` file, and the second one also
`--results` with a name of your own: then its tables go to a `.md` file beside that one, and this page stays as it is.
