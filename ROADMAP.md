# Roadmap

Line counts are LiteParse's Rust without its unit tests.

## Done
- [x] Call PDFium from Blood with no C glue
- [x] Text and JSON equal to LiteParse's, byte for byte, on all 14 fixtures (2 of those have no text without OCR)
- [x] Core types and config
- [x] Extraction, but for the parts listed in step 1
- [x] Layout
- [x] Text and JSON output, and the command line

## 1. Text and layout
Done when `.txt` and `.json` match `fixtures/expected`, or each difference is explained here.
- [x] Core types and config (`types.rs`, `config.rs`, about 1,500 lines)
- [x] Extraction: fonts, rotation, clipping, encoding repair, form values (`extract.rs`, about 6,500), with
      links, underlines, right-to-left order and tagged structure. Text items and page fields equal LiteParse's
      on every fixture (`scripts/compare_items.py`)
- [ ] Extraction, what is left:
  - Math set by TeX, which LiteParse turns into LaTeX (`tex_math.rs`, about 2,700). Such formulas come out as
    loose symbols, and the text around them is cut differently
  - The opt-in extras: image files, vector graphics, annotations, form field and structure tree lists, and
    the lookup of unknown glyphs by their outline (LiteParse's `LITEPARSE_FONT_DB_DIR`, ignored here so far)
  - The document metadata, which LiteParse gives its library callers but not its command line
- [x] Layout: lines, columns, spacing (`projection.rs`, about 6,500, with `figure_cluster.rs` and the grid search
      of `markdown_layout/tables.rs`). Text, items, lines, regions and figures equal LiteParse's on every fixture
      (`scripts/compare_layout.py`). The signals for the table models are left out, like the models
- [x] Text and JSON output, bookmarks, page selection, passwords, going on after a page that fails, and the commands
      `parse` and `batch-parse` (`output/`, `parser.rs`, `main.rs`, `batch_output.rs`). Checked by `scripts/compare.py`.
      Left out until their parts are ported, and refused with a message: OCR (so `--no-ocr` is needed), Markdown,
      files other than PDF, the opt-in extras above, layout blocks and complexity, and the commands `screenshot` and
      `is-complex`. The walk through the bookmarks turns back where one leads to itself, where LiteParse never ends
- [ ] macOS on Apple Silicon

## 2. Markdown
- [ ] Headings, lists, rule-based tables (`markdown_layout/`, about 16,700)

## 3. OCR
- [ ] Page rendering and an external OCR server, then merging (`ocr_merge.rs`, about 3,300)

## Later
- [ ] Table models, Office files, Node and Python packages, WebAssembly
- [ ] Speed comparison with LiteParse (none has been run)

## Open decisions
- Name: `bloodparse` is a placeholder
- When to make the repository public
