# Using bloodparse

What each kind of file needs, what can go wrong, and the options beyond the everyday ones. To build the program and run it
for the first time, see the [README](../README.md#quick-start).

[Office files](#office-files) · [Pictures](#pictures) · [OCR](#ocr) · [More options](#more-options) · [On a Mac](#on-a-mac)

The options are LiteParse's: `--target-pages 1-5,10`, `--max-pages`, `--password`, `--continue-on-page-error`,
`-o FILE` and more (`./bp parse --help`).

## Office files
Word, Excel and PowerPoint files (`.docx`, `.docm`, `.xlsx`, `.xlsm`, `.pptx`, `.pptm`) are read straight from the file for
Markdown and text, without LibreOffice and in milliseconds.

JSON has a place for each word, so there LibreOffice makes a PDF first, as for [all others](#all-others). So it does with an option
about pages, such as `--target-pages` or `--extract-images`, and for a file with a password or one that is damaged.
`--office-reader libreoffice` always goes that way, as LiteParse does, and `--office-reader direct` never does.
A file whose text would take more than 256 MB is not read.

### Word
The whole document is one page, as the file doesn't say where its pages end. Headings come from the styles, lists have the
numbers that Word gives them, and tables, links, quotes, bold and italic text are there too. Equations become LaTeX in Markdown.
Text boxes and the numbers of charts come after the paragraph they belong to. Each header comes once, at the start, and each footer once after the text,
without page numbers. Then come footnotes and endnotes, and comments with the words they are about.

Changes that are tracked are read as accepted. Hidden text is left out; `--include-hidden` reads it.

### Excel
Each sheet is a page. In Markdown its name is a heading, tables come apart where a row is empty, and lines of text above and below them
are paragraphs. In plain text there is a tab between columns. Numbers and dates look as Excel shows them, but for dates
in the system's own short format, which come out as 2026-03-04. Links, comments, text boxes, and the titles or descriptions of charts and pictures are there too.

Hidden sheets, rows and columns are left out, with a note that says so; `--include-hidden` reads them. Headers and footers for
printing are left out.

Files written by a program other than a spreadsheet, such as a script, often have formulas without results. If LibreOffice is
installed, it reads them, as it works the results out. If not, the formulas themselves are shown, with a message that says so.

### PowerPoint
Each slide is a page. Its title is a heading; a slide without one is called "Slide 7" in Markdown. Then come its texts, from the
top and from the left, with bullets and numbers as the slide, its layout or its master has them, and tables, links and equations.
A chart comes with its numbers as a table, and a diagram (SmartArt) with its words. Speaker notes follow under a heading of
their own, then comments with who wrote them.

The number and date of each slide are left out, and a footer comes only once. Hidden slides are left out with a note that says so,
and so are hidden shapes; `--include-hidden` reads both.

### All others
LibreOffice makes a PDF of an OpenDocument, RTF, CSV or older Word, Excel or PowerPoint file first, as in LiteParse. Install it with
`apt-get install libreoffice` or `brew install --cask libreoffice`. Each file takes a few seconds, and
one that takes over two minutes is given up, or over four if it needs a password. Files on stdin work too, but CSV and
other plain text need a file name. `--password` opens most Word and Excel files that need one, but no old `.ppt` files.

## Pictures
PNG, JPEG, GIF, BMP, TIFF, WebP and SVG files are read too, as a PDF of one page: the text comes from OCR, so
`--no-ocr` finds none. Of a file with several pages or frames, only the first is read, as in LiteParse. A picture counts
as 150 dpi if a PNG or JPEG file doesn't say otherwise. One whose pixels would take more than 512 MB is refused.

An SVG file can name pictures in other files on this computer. LiteParse shows them, but here they are left out, so that
nobody can send an SVG file to see pictures they mustn't. `--svg-linked-pictures` shows them, for SVG files you trust.
Pictures inside the SVG file itself are always shown.

Some made-up SVG files fill the memory, never finish or end the program, and a `batch-parse` with it, as in LiteParse.
Read those of strangers only one at a time, with a limit on memory and time that you set around `bp`.

## OCR
OCR is on unless `--no-ocr` is given, as in LiteParse, and only pages that need it are read. The engine is Tesseract
5.5.2, built by `scripts/setup.sh` with the settings LiteParse uses, so both read the same text.

Tesseract needs a file for each language, which is downloaded the first time it is used: 15 MB for English, 2 to 101 MB
for others. The files are kept in `~/.tesseract-rs/tessdata`, which LiteParse uses too, or in the folder that
`--tessdata-path` or the variable `TESSDATA_PREFIX` names. They come from
[tessdata_best](https://github.com/tesseract-ocr/tessdata_best), and one whose hash isn't the expected one is refused.
Without a direct connection, for example behind a proxy, save the file there yourself. `--ocr-language fra` reads French,
and `--ocr-language fra+eng` both.

### With ocria-nano

LiteParse's other engine, ocria-nano, finds and reads lines with small neural networks. It needs LlamaIndex's models,
which don't come with this. **They aren't open source**: read
[their licence](https://huggingface.co/llamaindex/OCRia-nano/blob/v1.5.2/LICENSE) first, which limits who may use them and
for what. LiteParse's command `lit models pull ocria-nano` downloads them, with [ONNX Runtime](https://onnxruntime.ai), to
`~/.cache/liteparse/models/ocria-nano`, and this program looks there too. The variable `LITEPARSE_MODEL_DIR` names
another folder that has `ocria-nano` in it, and `ORT_DYLIB_PATH` another ONNX Runtime library. The program runs what is in
that library.

As in LiteParse, this engine is used once both are there, and so is the table model that comes with it.
`--ocr-backend tesseract` goes back to Tesseract. `--with-tiling` reads large pages of small print in parts.

### With a server

`--ocr-server-url URL` sends the pages to a server instead, one that works with LiteParse: it gets a POST with a form
that has the page's picture (`file`, a PNG) and `language`, and answers with JSON.
`--ocr-server-header "Name: Value"`, `--ocr-language`, `--num-workers` and
`--dpi` work as in LiteParse. A request that fails is sent up to 10 times, which can take over a minute.

**Don't use an `https` server for documents that matter.** Such requests go through the TLS package that comes with
Blood, whose authors call it unaudited and tell people not to use it in production. A flaw in it could let someone on
the network read the pages, or answer in the server's place. It also needs a server with TLS 1.3 and a certificate from
the system's own list (`SSL_CERT_FILE` is ignored), and doesn't check whether a certificate was revoked. The program
prints a warning, but not when an `http` server redirects to an `https` one: no page goes there then, but the answer
comes from there. Plain `http` isn't encrypted at all, so keep it to a server on the same machine or a network you
trust. For a server elsewhere, use a tunnel, such as `ssh -L`, and the tunnel's local address.

Unlike in LiteParse, `HTTP_PROXY` and `HTTPS_PROXY` are ignored, and the headers `Host`, `Content-Length` and
`Transfer-Encoding` can't be set, so a server that goes by the host name needs that name in the URL. What else differs a
little is listed in [ROADMAP.md](../ROADMAP.md#small-differences-from-liteparse-that-are-left).

## More options

Extras come with `--extract-annotations`, `--extract-form-fields`, `--extract-structure-tree`,
`--extract-vector-graphics`, `--extract-xfa-packets`, `--extract-content-bounds`, `--extract-text-metadata` and
`--extract-images --image-output-dir DIR`. `--complexity` adds what `is-complex` says of each page. All but the image files are in the JSON.

`--extract-blocks`, with `--format json`, lists the blocks of each page: headings, paragraphs, list items, tables with a box for
each cell, code, rules and figures. Each has its box and the places in `text_items` of the text it was read from. They are
the blocks that the Markdown is written from.

Markdown has options of its own: `--image-mode off|placeholder|embed`, `--no-links` and `--keep-headers-footers`.

`--table-model FILE` has a neural network in LiteParse's format help to find tables and the parts of a page. No weights
come with this. LlamaIndex publishes some for LiteParse, under a licence with limits on who may use them and for what,
so read it first. A `.bin` file runs as it is. An `.onnx` file needs [ONNX Runtime](https://onnxruntime.ai): name its library in
`ORT_DYLIB_PATH`, or put it at `runtime/libonnxruntime.so` (`runtime/libonnxruntime.dylib` on a Mac) beside the model. The
program runs what is in that file, so only name a model in a folder you trust. If the model can't be used, a warning says so and the tables are found without it.
Without this option, the model of an installed ocria-nano is used.

Some fonts hide what their glyphs mean. If `LITEPARSE_FONT_DB_DIR` names a folder with a database of glyph shapes in
LiteParse's format, such glyphs are looked up there. No database comes with this.

## On a Mac
`scripts/setup.sh` needs Apple's command line tools, CMake and Rust. If the libraries of Tesseract don't build because an
older Xcode can't read the newer SDK of the command line tools, use those alone:
`export DEVELOPER_DIR=/Library/Developer/CommandLineTools`. What is built is for macOS 15 or later. `bp` finds PDFium by the
full path of `vendor/lib`, so run `scripts/setup.sh` and `blood build -o ./bp` again after moving the folder.

For text whose font isn't in the PDF, PDFium takes a font of the system, and a Mac has many. So sizes and positions of such
text, and sometimes its spaces and line breaks, differ from those on a Linux computer without these fonts. LiteParse does
the same.
