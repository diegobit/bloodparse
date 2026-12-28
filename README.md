# bloodparse

A port of [LiteParse](https://github.com/run-llama/liteparse), LlamaIndex's local document parser,
to the [Blood](https://github.com/anomalyco/blood) programming language, on top of PDFium.

**Status: early.** It prints each word with its page and box. No layout, JSON, Markdown or OCR yet.
See [ROADMAP.md](ROADMAP.md). Tested on Linux x86-64; macOS on Apple Silicon is not tested yet.
Blood is pre-alpha, so don't use this in production.

```sh
scripts/setup.sh                      # Blood 0.0.25 and PDFium; needs Clang 16+
export PATH="$HOME/.blood/bin:$PATH"
blood build -o ./bp
LD_LIBRARY_PATH=vendor/lib ./bp fixtures/pdf/sample.pdf
```

Output columns: page, x, y, width, height, word (origin top left).

Apache-2.0. See [NOTICE](NOTICE).
