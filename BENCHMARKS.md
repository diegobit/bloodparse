# bloodparse against LiteParse

LiteParse 2.26.0, at the commit this port follows. Lower is better, but for pages/s.

`+20%` means that the loser took 20% more: time, memory or size. For times and memory it is the median over pairs of runs,
one of each program, so it can differ by a few points from what the two medians shown give.

The table was measured at the commit that it names, with Blood 0.0.25. Since then main has gained table models, layout blocks,
pictures, a second OCR engine, a step of its own for tables of numbers and readers for Office files, which make the program larger, and plain text, OCR and more
[got faster](CHANGELOG.md#speed). None of that is in these numbers.

<!-- table: written by scripts/benchmark.py -->
Intel(R) Xeon(R) Processor @ 2.10GHz, 4 cores, Linux x86_64, 2026-12-28. Medians of 20 runs (OCR: 5; builds: 3 fresh, 5 incremental). bloodparse at 1cc8534, Blood 0.0.25, Rust 1.100.1. All 41 outputs compared were equal, byte for byte. bloodparse timed against itself differed by up to 2.9% in time and 0.2% in memory.

| Benchmark | bloodparse | LiteParse | Winner |
| :--- | ---: | ---: | :--- |
| **Parsing speed** | | | |
| Apple 10-K, 121 pages, to text | 496 ms | 424 ms | 🦀 LiteParse +19% |
| Apple 10-K, 121 pages, to JSON | 506 ms | 452 ms | Unclear |
| Apple 10-K, 121 pages, to Markdown | 662 ms | 545 ms | 🦀 LiteParse +19% |
| 11 documents to Markdown, 576 pages, in one run | 126 pages/s | 129 pages/s | Unclear |
| One-page PDF, start to finish | 9.4 ms | 10.9 ms | 🩸 bloodparse +14% |
| 64 MB PDF full of pictures, to text | 29 ms | 34 ms | 🩸 bloodparse +14% |
| 20 pages to PNG pictures | 409 ms | 462 ms | 🩸 bloodparse +14% |
| Reading a scan with OCR, 6 pages | 6.9 s | 7.2 s | Unclear |
| **Memory and size** | | | |
| Peak RAM, Apple 10-K to text | 39.3 MiB | 37.7 MiB | 🦀 LiteParse +4% |
| Peak RAM, Apple 10-K to JSON | 45.8 MiB | 43.1 MiB | 🦀 LiteParse +6% |
| Peak RAM, Apple 10-K to Markdown | 48.0 MiB | 48.5 MiB | Tie |
| Peak RAM, the 11 documents in one run | 93.0 MiB | 96.8 MiB | 🩸 bloodparse +3% |
| Peak RAM, one-page PDF | 15.2 MiB | 17.5 MiB | 🩸 bloodparse +15% |
| Peak RAM, 64 MB PDF full of pictures | 21.6 MiB | 24.6 MiB | 🩸 bloodparse +14% |
| Peak RAM, 20 pages to PNG pictures | 69.3 MiB | 72.1 MiB | 🩸 bloodparse +4% |
| Peak RAM, the scan with OCR | 227.7 MiB | 205.1 MiB | 🦀 LiteParse +11% |
| Program size, without PDFium | 8.7 MiB | 21.0 MiB | 🩸 bloodparse 2.4× |
| **Build speed** | | | |
| Fresh development build | 20.3 s | 122.7 s | 🩸 bloodparse 6.0× |
| Incremental development build | 3.01 s | 5.37 s | 🩸 bloodparse 1.7× |
| Fresh release build | 40.5 s | 213.7 s | 🩸 bloodparse 5.3× |
| Incremental release build | 3.93 s | 54.32 s | 🩸 bloodparse 13.3× |
<!-- end of table -->

## How to read it
- Both programs were given the same files and flags, and their output was equal, byte for byte, before anything was timed.
  All rows but those with OCR are with `--no-ocr`.
- OCR is Tesseract in both, in the same version, with its default number of workers. The scan is made by the script from
  six pages of the 10-K. Most of that time is Tesseract's own.
- Both use the same PDFium library to read the PDF. Its share of the time is the same for both, so the gap between the code
  in Blood and in Rust is wider than these rows show.
- The 11 documents are Apple's 2024 10-K, from LiteParse's repository, and 10 papers from arXiv.
- Both are built with their default release settings, for the same processors (`x86-64-v3`, Blood's default). A plain `cargo build --release` of LiteParse, for
  any x86-64 processor, was timed too: see `liteparse_default` in `benchmarks/results.json`.
- **Size and build speed don't compare like with like.** Both have Tesseract inside, but LiteParse, built with
  `--no-default-features --features tesseract`, has parts that the commit measured lacks, such as table models and layout
  blocks, and more packages to compile.
- Blood checks for integer overflow in release builds, and Rust doesn't unless told to.
- A fresh build starts with packages downloaded and Tesseract built, and nothing else compiled. An incremental one follows
  a change to the same constant of the layout code in both.
  Cargo compiles release builds without its incremental mode, which is off by default there, and that was left as it is.
- "Tie" means that the gap is at most 2%, or no more than bloodparse differed from itself: in time for times, in memory for
  memory. Program size has no noise, so there any gap counts.
- "Unclear" means a larger gap, but runs so uneven that the interval around the median ratio includes 1. For the rows with
  20 runs it is a 95% interval. For OCR (5 pairs) and builds (5 incremental, 3 fresh) there are too few runs for that: the
  interval is from the lowest ratio to the highest, which covers 94% and 75%. So those winners are less sure.
- It was measured on a shared cloud machine, so take small gaps lightly, and expect other numbers on other hardware.

## Run it again
```sh
scripts/setup.sh
export PATH="$HOME/.blood/bin:$PATH"
scripts/benchmark.py                  # about 45 minutes; needs cargo, git and CMake
scripts/benchmark.py --only runs      # speed, memory and size only
```
It writes `benchmarks/results.json`, with every single measurement, and the table above.
