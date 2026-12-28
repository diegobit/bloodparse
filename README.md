# bloodparse

A port of [LiteParse](https://github.com/run-llama/liteparse), LlamaIndex's local document parser,
to the [Blood](https://github.com/anomalyco/blood) programming language, on top of PDFium.

**Status: early.** It reads text with its position, font and style, lays it out in lines, columns and regions,
and prints each word with its page and box. No text, JSON, Markdown or OCR output yet.
See [ROADMAP.md](ROADMAP.md). Tested on Linux x86-64; macOS on Apple Silicon is not tested yet.
Blood is pre-alpha, so don't use this in production.

```sh
scripts/setup.sh                      # Blood 0.0.25 and PDFium; needs Clang 16+
export PATH="$HOME/.blood/bin:$PATH"
blood build -o ./bp
LD_LIBRARY_PATH=vendor/lib ./bp fixtures/pdf/sample.pdf
```

Output columns: page, x, y, width, height, word (origin top left). With `--items` it prints what it read
from each page as a line of JSON, and with `--layout` each page after layout, for checking against LiteParse.

Apache-2.0. See [NOTICE](NOTICE).
