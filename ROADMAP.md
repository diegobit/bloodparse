# Roadmap

Line counts are LiteParse's Rust without its unit tests.

## Done
- [x] Call PDFium from Blood with no C glue
- [x] Words with boxes; same words as LiteParse on 13 of 14 fixtures (2 of those have no text without OCR)

## 1. Text and layout
Done when `.txt` and `.json` match `fixtures/expected`, or each difference is explained here.
- [ ] Core types and config (`types.rs`, `config.rs`, about 1,500 lines)
- [ ] Extraction: fonts, rotation, clipping, encoding repair, form values (`extract.rs`, about 6,500)
- [ ] Layout: lines, columns, spacing (`projection.rs`, about 6,500)
- [ ] Text and JSON output, page selection, passwords, command-line options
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
