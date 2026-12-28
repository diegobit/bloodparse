# bloodparse

A port of [LiteParse](https://github.com/run-llama/liteparse), LlamaIndex's local document parser,
to the [Blood](https://github.com/anomalyco/blood) programming language, on top of PDFium.

**Status: early.** It reads the text already in a PDF, lays it out in lines and columns, and writes it as text,
JSON or Markdown. No OCR yet, so a scan comes out empty; `is-complex` says which pages need it.
See [ROADMAP.md](ROADMAP.md). Tested on Linux x86-64; macOS on Apple Silicon is not tested yet.
Blood is pre-alpha, so don't use this in production.

```sh
scripts/setup.sh                      # Blood 0.0.25 and PDFium; needs Clang 16+
export PATH="$HOME/.blood/bin:$PATH"
blood build -o ./bp
export LD_LIBRARY_PATH=vendor/lib
./bp parse fixtures/pdf/sample.pdf --no-ocr                  # text
./bp parse fixtures/pdf/sample.pdf --no-ocr --format json    # text with boxes, fonts and bookmarks
./bp parse fixtures/pdf/sample.pdf --no-ocr --format markdown  # headings, lists, tables and figures
./bp batch-parse fixtures/pdf out --no-ocr                   # every PDF in a directory
./bp screenshot fixtures/pdf/sample.pdf -o screenshots       # each page as a PNG file
./bp is-complex fixtures/pdf/receipt_scan.pdf                # which pages need OCR, and why
```

The options are LiteParse's: `--target-pages 1-5,10`, `--max-pages`, `--password`, `--continue-on-page-error`,
`-o FILE` and more (`./bp parse --help`). LiteParse runs OCR unless told not to; as that isn't ported,
`--no-ocr` is needed for now. An option that needs a part not ported yet stops with a message.

Extras come with `--extract-annotations`, `--extract-form-fields`, `--extract-structure-tree`,
`--extract-vector-graphics`, `--extract-xfa-packets` and `--extract-images --image-output-dir DIR`.

Markdown has options of its own: `--image-mode off|placeholder|embed`, `--no-links` and `--keep-headers-footers`.

Some fonts hide what their glyphs mean. If `LITEPARSE_FONT_DB_DIR` names a folder with a database of glyph shapes in
LiteParse's format, such glyphs are looked up there. No database comes with this.

Apache-2.0. See [NOTICE](NOTICE).
