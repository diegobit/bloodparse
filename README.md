# bloodparse

A port of [LiteParse](https://github.com/run-llama/liteparse), LlamaIndex's local document parser,
to the [Blood](https://github.com/anomalyco/blood) programming language, on top of PDFium.

**Status: early.** It reads the text already in a PDF, lays it out in lines and columns, and writes it as text,
JSON or Markdown. Word, Excel, PowerPoint and similar files are read too, if LibreOffice is installed. Scans and
other pages without usable text are read with OCR, by the built-in Tesseract or a server of yours.
See [ROADMAP.md](ROADMAP.md). Tested on Linux x86-64; macOS on Apple Silicon is not tested yet.
Blood is pre-alpha, so don't use this in production.

```sh
scripts/setup.sh                      # Blood 0.0.25, PDFium and Tesseract; needs Clang 16+ and CMake
export PATH="$HOME/.blood/bin:$PATH"
blood build -o ./bp
export LD_LIBRARY_PATH=vendor/lib
./bp parse fixtures/pdf/sample.pdf --no-ocr                  # text
./bp parse fixtures/pdf/sample.pdf --no-ocr --format json    # text with boxes, fonts and bookmarks
./bp parse fixtures/pdf/sample.pdf --no-ocr --format markdown  # headings, lists, tables and figures
./bp parse report.docx --no-ocr                              # an Office file, with LibreOffice
./bp batch-parse fixtures/pdf out --no-ocr                   # every document in a directory
./bp screenshot fixtures/pdf/sample.pdf -o screenshots       # each page as a PNG file
./bp is-complex fixtures/pdf/receipt_scan.pdf                # which pages need OCR, and why
./bp parse fixtures/pdf/receipt_scan.pdf                     # a scan, read with OCR
```

The options are LiteParse's: `--target-pages 1-5,10`, `--max-pages`, `--password`, `--continue-on-page-error`,
`-o FILE` and more (`./bp parse --help`). An option that needs a part not ported yet stops with a message.

It aims to give the output LiteParse gives, but for some bugs of LiteParse that are fixed here: see
[DIFFERENCES.md](DIFFERENCES.md).

## Office files
LibreOffice makes a PDF of a Word, Excel, PowerPoint, OpenDocument, RTF or CSV file first, as in LiteParse. Install it with
`apt-get install libreoffice` or `brew install --cask libreoffice`. Each file takes a few seconds, and
one that takes over two minutes is given up, or over four if it needs a password. Files on stdin work too, but CSV and
other plain text need a file name. `--password` opens most Word and Excel files that need one, but no old `.ppt` files.
Pictures such as PNG and JPEG are not ported yet.

## OCR
OCR is on unless `--no-ocr` is given, as in LiteParse, and only pages that need it are read. The engine is Tesseract
5.5.2, built by `scripts/setup.sh` with the settings LiteParse uses, so both read the same text.

Tesseract needs a file for each language, which is downloaded the first time it is used: 15 MB for English, 2 to 101 MB
for others. The files are kept in `~/.tesseract-rs/tessdata`, which LiteParse uses too, or in the folder that
`--tessdata-path` or the variable `TESSDATA_PREFIX` names. They come from
[tessdata_best](https://github.com/tesseract-ocr/tessdata_best), and one whose hash isn't the expected one is refused.
Without a direct connection, for example behind a proxy, save the file there yourself. `--ocr-language fra` reads French,
and `--ocr-language fra+eng` both.

LiteParse's other engine, ocria-nano, is not ported.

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
little is listed in [ROADMAP.md](ROADMAP.md#small-differences-from-liteparse-that-are-left).

## More options

Extras come with `--extract-annotations`, `--extract-form-fields`, `--extract-structure-tree`,
`--extract-vector-graphics`, `--extract-xfa-packets` and `--extract-images --image-output-dir DIR`.

Markdown has options of its own: `--image-mode off|placeholder|embed`, `--no-links` and `--keep-headers-footers`.

`--table-model FILE` has a neural network in LiteParse's format help to find tables and the parts of a page. No weights
come with this. LlamaIndex publishes some for LiteParse, under a licence with limits on who may use them and for what,
so read it first. A `.bin` file runs as it is. An `.onnx` file needs [ONNX Runtime](https://onnxruntime.ai): name its library in
`ORT_DYLIB_PATH`, or put it at `runtime/libonnxruntime.so` beside the model. The program runs what is in that file, so only
name a model in a folder you trust. If the model can't be used, a warning says so and the tables are found without it.

Some fonts hide what their glyphs mean. If `LITEPARSE_FONT_DB_DIR` names a folder with a database of glyph shapes in
LiteParse's format, such glyphs are looked up there. No database comes with this.

[BENCHMARKS.md](BENCHMARKS.md) compares speed, memory, size and build times with LiteParse's.

Apache-2.0. See [NOTICE](NOTICE).
