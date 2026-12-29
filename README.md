<h1 align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/banner-dark.svg">
  <img src="docs/images/banner-light.svg" width="100%" alt="bloodparse. A PDF page hangs like a blood bag. A tube runs from it to three vials, which fill with text, JSON and Markdown.">
</picture>
</h1>

<p align="center">
  <b>Draws the text, tables and layout out of documents, on your own machine.</b><br>
  A port of LlamaIndex's <a href="https://github.com/run-llama/liteparse">LiteParse</a> to the
  <a href="https://github.com/anomalyco/blood">Blood</a> programming language, on top of PDFium.
</p>

<p align="center">
  <a href="https://github.com/doug-andrade/bloodparse/actions/workflows/ci.yml"><img src="https://github.com/doug-andrade/bloodparse/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI status"></a>
  <a href="https://github.com/anomalyco/blood"><img src="https://img.shields.io/badge/written_in-Blood_0.0.26-c8102e?labelColor=1b0f11" alt="Written in Blood 0.0.26"></a>
  <a href="ROADMAP.md"><img src="https://img.shields.io/badge/ports-LiteParse_2.26.0-c8102e?labelColor=1b0f11" alt="Ports LiteParse 2.26.0"></a>
  <a href="#quick-start"><img src="https://img.shields.io/badge/runs_on-Linux_x86--64_|_macOS_arm64-8a0c1f?labelColor=1b0f11" alt="Runs on Linux x86-64 and macOS arm64"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-8a0c1f?labelColor=1b0f11" alt="License: Apache-2.0"></a>
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#what-goes-in-what-comes-out">Formats</a> ·
  <a href="#blood-work">Benchmarks</a> ·
  <a href="docs/usage.md">Guide</a> ·
  <a href="ROADMAP.md">Roadmap</a>
</p>

<p>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/before-after-dark.svg">
  <img src="docs/images/before-after-light.svg" width="100%" alt="On the left, a page of a made-up lab report, with a red box around each piece of text that bloodparse found. On the right, the Markdown it made: headings, a paragraph with bold text, a table of four blood tests and a numbered list.">
</picture>
</p>

<p align="center"><sub>Real output, from <code>./bp parse docs/images/blood_count.pdf --no-ocr --format markdown</code></sub></p>

> [!WARNING]
> **Early work, on a pre-alpha language: don't use it in production.** It is tested on Linux x86-64, and on
> one Mac with Apple Silicon ([what differs there](docs/usage.md#on-a-mac)). Old and handwritten
> scans are read [badly](docs/accuracy.md#scans), and photos are hardly tested.

## Quick start

```sh
curl -fsSL https://github.com/doug-andrade/bloodparse/releases/latest/download/install.sh | sh
```

or with a package manager:

```sh
npm install -g bloodparse    # or without installing: npx -y bloodparse parse report.pdf
pip install bloodparse       # or without installing: uvx bloodparse parse report.pdf
```

It runs on Linux on x86-64 with glibc 2.28 or later (Debian 10, Ubuntu 20.04, RHEL 8 and newer, not Alpine) and a processor
with AVX2, and on macOS 15 or later on Apple Silicon. The npm and pip packages are also libraries for
[Node](packages/node/README.md) and [Python](packages/python/README.md).

Then draw some:

```sh
bloodparse parse report.pdf                      # text, laid out as on the page
bloodparse parse report.pdf --format markdown    # headings, lists, tables and figures
bloodparse parse report.pdf --format json        # text with boxes, fonts and bookmarks
bloodparse batch-parse reports out               # every document in a directory
bloodparse batch-parse reports out --jobs 4      # the same, 4 documents at a time
bloodparse screenshot report.pdf -o pages        # each page as a PNG file
bloodparse is-complex report.pdf                 # which pages need OCR, and why
```

OCR is on by default, for the pages that need it. The first time, it downloads 15 MB for English. `--no-ocr` turns it off.

For coding agents: `npx skills add doug-andrade/bloodparse` teaches Claude Code, Codex, Cursor and others to read documents
with it.

<details>
<summary><b>Build it yourself</b></summary>

You need Linux on x86-64, or a Mac with Apple Silicon, with Git, Python 3, Clang 16 or later, CMake and
[Rust](https://rustup.rs). The setup script gets the rest: Blood, PDFium, Tesseract and resvg. It takes a few minutes the
first time.

```sh
git clone https://github.com/doug-andrade/bloodparse
cd bloodparse
scripts/setup.sh
export PATH="$HOME/.blood/bin:$PATH"
blood build -o ./bp
export LD_LIBRARY_PATH=vendor/lib    # not needed on a Mac
./bp parse report.pdf
```

</details>

## What goes in, what comes out

| In | Read with |
|:---|:---|
| **PDF** | [Our own reader](docs/usage.md#more-options), and PDFium for the pages that it doesn't understand in full |
| **Scans**, and pages without usable text | OCR: the built-in Tesseract, or [a server of yours](docs/usage.md#with-a-server) |
| **PNG, JPEG, GIF, BMP, TIFF, WebP, SVG** | OCR, as a PDF of one page |
| **Word** (.docx), **Excel** (.xlsx) and **PowerPoint** (.pptx) as Markdown or text | Nothing else: they are read [directly](docs/usage.md#office-files) |
| **OpenDocument, RTF, CSV**, older Office files, and those above as JSON | LibreOffice, if it is [installed](docs/usage.md#all-others) |

| Out | What you get |
|:---|:---|
| **Text** | Lines and columns where they are on the page |
| **JSON** | Each piece of text with its box, font and size, and the bookmarks |
| **Markdown** | Headings, lists, links, tables, figures, code, and math set by TeX as LaTeX |
| **PNG** | Pictures of the pages |
| **Extras** | [Annotations, form fields, images and more](docs/usage.md#more-options), if you ask |

There are packages for [Python and Node](packages/README.md). The one for [the browser](packages/wasm/README.md), with
WebAssembly, isn't published yet, so you build it yourself. Other Blood projects can
[depend on it from Git](packages/blood/README.md).

## Blood work

<p>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/blood-work-dark.svg">
  <img src="docs/images/blood-work-light.svg" width="100%" alt="Benchmarks against LiteParse, drawn as a lab report. LiteParse is faster on a 121-page document to text and Markdown. bloodparse is faster on a one-page PDF and at drawing pages, and it is smaller and builds faster. Every number is in the table in BENCHMARKS.md.">
</picture>
</p>

In these measurements long documents are LiteParse's: it turns 121 pages into text or Markdown faster. bloodparse starts sooner,
draws pages faster, and builds much faster. They are of an older version; since then
[plain text and OCR got faster](CHANGELOG.md#speed). Program size and build times don't compare like with like, since LiteParse had parts that
the version measured here lacked. [BENCHMARKS.md](BENCHMARKS.md) has every row, how each was measured, and the script to
run it again.

## Same blood type

The aim is the output that LiteParse gives, byte for byte, or better. Its own saved results are in this repository, and every change is
checked against them.

- **510 real contracts, 9,348 pages.** Before the changes below, text, JSON and Markdown equalled LiteParse's
  on every one.
- **Then better, on purpose.** Two faults that those contracts showed in both programs are fixed here since, along with other
  bugs of LiteParse. Tables of numbers are read by a step of our own, which keeps rows apart that LiteParse puts in one cell,
  and columns of text are mixed less often.
  [DIFFERENCES.md](DIFFERENCES.md) lists each one, and [docs/accuracy.md](docs/accuracy.md) has the scores.
- **Not all there yet.** Some small differences are left.
  [ROADMAP.md](ROADMAP.md#small-differences-from-liteparse-that-are-left) has them.

## Before you let strangers' files in

- **Don't send documents that matter to an `https` OCR server.** Blood's TLS package is unaudited.
  [Use a tunnel instead](docs/usage.md#with-a-server).
- **Set limits on time and memory for files from strangers.** bloodparse has none that hold for all files. A made-up PDF of 2 KB
  or an SVG file can keep it busy without end, or fill the memory until the program is ended.
  [How to run it safely](SECURITY.md#if-you-read-files-from-strangers).

## Give blood

Bug reports are welcome, above all a document that comes out wrong.
[CONTRIBUTING.md](CONTRIBUTING.md) has how to build, check and send a change, and [CHANGELOG.md](CHANGELOG.md) what is new.
Report a security problem [in private](SECURITY.md), not in an issue.

## Donors

bloodparse is a port, and [LiteParse](https://github.com/run-llama/liteparse) by LlamaIndex did the hard thinking.
[PDFium](https://pdfium.googlesource.com/pdfium/) draws the PDFs and reads those that our own reader can't, [Tesseract](https://github.com/tesseract-ocr/tesseract)
the scans, and [resvg](https://github.com/linebender/resvg) draws the SVG files. [NOTICE](NOTICE) credits everyone.

Not affiliated with LlamaIndex or the Blood team. Licensed under [Apache-2.0](LICENSE).
