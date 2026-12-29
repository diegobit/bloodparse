# Working in this repo

A Blood port of LiteParse 2.26.0 (Rust). The goal is the same output, checked against saved outputs.
Doug (@doug-andrade) maintains it, and decides where this file says so. For people, [CONTRIBUTING.md](CONTRIBUTING.md) has
the short version.

## Commands
- `scripts/setup.sh` once, then `export PATH="$HOME/.blood/bin:$PATH"`
- Loop: `blood check`, `blood test`, `blood build -o ./bp`, `scripts/compare.py`
- `scripts/compare.py` compares the text, JSON and Markdown output byte for byte.
- `scripts/compare_items.py -v` compares every text item and page field with LiteParse's, before layout, and
  `scripts/compare_layout.py -v` compares the pages after it. They read the hidden command
  `bp dump FILE [--layout] [--markdown]`
- `scripts/compare_signals.py -v` compares what the Markdown text rules say about each page and line
  (`bp dump FILE --signals`)
- `scripts/compare_text_tables.py -v` compares the tables without drawn lines (`bp dump FILE --text-tables`)
- `scripts/compare_ruled_tables.py -v` compares those with drawn lines (`bp dump FILE --ruled-tables`)
- `scripts/compare_blocks.py` compares the layout blocks (`--extract-blocks`), also with OCR and made-up table models; with
  `--with LITEPARSE PDF...` those of any PDF with a LiteParse build
- `scripts/compare_extras.py` compares the opt-in extras, image files and metadata (`bp dump FILE --metadata`)
- `scripts/compare_screenshots.py` compares the pictures of pages (`bp screenshot`, `bp dump FILE --screenshots`), and
  with `--with LITEPARSE DUMP_SCREENSHOTS PDF...` those of any PDF with a LiteParse build
- `scripts/compare_complexity.py` compares which pages need OCR and why (`is-complex` and `--complexity`)
- `scripts/compare_ocr_merge.py -v` compares what merging made-up OCR results into pages gives
  (`bp dump FILE --ocr-merge`)
- `scripts/compare_ocr.py` compares parses with OCR on, and what they send, against a stand-in for an OCR server
  (`scripts/ocr_stand_in.py`); with `--with LITEPARSE PDF...` those of any PDF with a LiteParse build
- `scripts/compare_table_model.py -v` compares what table models with made-up weights read and find, and the parses
  with them (`bp dump FILE --table-model MODEL`); with `--with LITEPARSE DUMP_TABLE_MODEL PDF...` those of any PDF
- `scripts/compare_tesseract.py` compares parses with the built-in OCR; with `--with LITEPARSE PDF...` those of any PDF
  with a LiteParse build that has Tesseract
- `scripts/compare_ocria.py` compares the OCR engine ocria-nano with made-up models, on made-up pictures and in parses
  (`bp dump PICTURE --ocria`); with `--with LITEPARSE DUMP_OCRIA FILE...` on any PDF or picture
- `scripts/compare_office.py` compares how files other than PDFs are read, with a stand-in for LibreOffice
  (`scripts/office_stand_in.sh`); with `--with LITEPARSE FILE...` those of any file with a LiteParse build and the real one
- `scripts/build_packages.sh` puts `./bp` into the Node and Python packages (`packages/README.md`) and builds them, and
  `scripts/test_packages.sh` installs and tests them. `scripts/compare_packages.py --with LITEPARSE` compares them with
  LiteParse's packages, field by field; run it after a change to `packages`, `library_json.blood`, `serve.blood` or
  `parse_session.blood`. Publish nothing and reserve no name without Doug's word.
- `scripts/test_blood_package.sh` builds and tests `packages/blood/sample`, a project that depends on this one through Git. Run
  it after a change to a `package.blood`, `library.blood` or public names
- `scripts/compare_pictures.py` compares the PDFs made of picture files (`bp dump FILE --picture-pdf`); with
  `--with LITEPARSE DUMP_PICTURE_PDF PICTURE...` those of any picture with a LiteParse build
- `scripts/build_wasm.sh` builds packages/wasm (needs clang, lld and llvm). Then `node --test
  packages/wasm/package.test.mjs`, `node scripts/check_wasm_browser.mjs`, and `node scripts/compare_wasm.mjs`, which
  compares with what LiteParse's WebAssembly package gave; with `--with DIR PDF...` with a build of it
- `scripts/benchmark.py` measures speed, memory, size and build times against LiteParse and writes the table in
  `BENCHMARKS.md` (about 45 minutes, on an otherwise idle machine). Don't write numbers there by hand
- `scripts/accuracy.py --work DIR` scores words, reading order and tables on real pages with known answers, for `./bp` and any
  other program (`--tool`), and `--worst ROW` lists the pages that lose most. Run it before and after a change that makes
  output differ from LiteParse's on purpose; `docs/accuracy.md` has the results. `scripts/accuracy_test.py` tests the scoring.
  Never add files of the test sets to the repository
- `scripts/readme_images.py` draws the README's pictures in `docs/images`. Run it after the table in `BENCHMARKS.md`
  changes, and with `--demo` after a change to the output for `docs/images/blood_count.pdf`. Don't edit the pictures by hand
- `blood test` loads PDFium, so run `sudo ldconfig "$PWD/vendor/lib"` once, or tests stop with
  "libpdfium.so" not found. A Mac doesn't need this
- On a Mac, run `blood test` and the checks with `scripts/without_mac_fonts.sh` in front: `fixtures` holds output made
  without its fonts. `scripts/compare.py --with LITEPARSE [PDF...]` compares with a LiteParse build instead, with them.
  `blood test` leaves out one test there, as macOS allows no file names that aren't UTF-8
- Finish: also `blood lint`

## Commits and pull requests
- Doug asked for no links to private pages. Leave the `Claude-Session` line out of commits. In pull requests, leave out
  "Generated with Claude Code", session links, and the "Requested by" line with its thread link. Keep the
  `Co-Authored-By` line in commits.
- A pull request opened from a cloud thread gets a "Generated by" footer with a session link. Send the description once
  more with `gh api -X PATCH` after opening it: the footer stays, but its link becomes a general one.

## Blood
- Pinned to 0.0.26 in `package.blood`. The language changes often; don't bump it as part of other work.
- It is newer than most training data. Read `~/.blood/toolchains/v0.0.26/share/skill/SKILL.md` before
  writing Blood, and use `blood guide std`, `blood guide ffi` and `blood guide testing`. Don't guess syntax.

## The library and the program
- The folder itself is the library, a package that other projects fetch. `program` has the command line program and `wasm`
  the WebAssembly module, each a package of the workspace. All share the namespace `bloodparse`, so a name of `program` used
  in the library passes `blood check` here and fails for others: only `scripts/test_blood_package.sh` finds that.
- The library may not use `std.Unsafe`, `provide` a host layer or `Pdfium`, or have a `main`: Blood refuses that in a fetched
  package. A `priv` name can't be used from `program` or `wasm`.
- A new C function goes into `symbols` of the package that declares it, and a new callback into `allow_callbacks` in
  `packages/blood` too.

## PDFium safety
- The ownership checker does not catch C code holding a pointer. PDFium keeps pointing at the PDF bytes
  after `FPDF_LoadMemDocument64`, so whatever opens a document from bytes holds them with `defer keep(input)`.
  Without it, pages came back empty or failed, once with exit code 0. Check the PDFium header for lifetime rules on
  every new call.
- A file on disk is opened by its path (`PdfInput.File`), and PDFium reads from it as needed. Don't read it whole for an
  ordinary parse: that made a 64 MB PDF take 64 MB more memory.
- Only `write_file_block` in `pdf_save.blood` is called by C. Since it is there, waits in tests are real, also under
  `Tasks.Deterministic`, so tests with retries set them to 0.
- Pair every open with a `defer` close, in order: text page, page, document.
- PDFium is not thread-safe. Keep calls on one thread. While OCR requests run in tasks, only the task that parses
  renders pages.
- Keep PDFium types out of the layout code, so a pure-Blood reader could replace PDFium later.

- What PDFium drew before changes later pictures a little, even in a document opened again. So the pictures for the
  table model are drawn when LiteParse draws them, which during OCR is between those for OCR.

## WebAssembly
- The module keeps nothing between calls: each gets the document and the options, and JavaScript holds the rest
  (`wasm/wasm.blood`, `outside_ocr.blood`). Tasks run at once there, so nothing may wait for one that waits too.
- A new PDFium function in `pdfium.blood` needs nothing more: `wasm/gen_shim.py` writes its wrapper from the declaration.
  A new C function from elsewhere has to be in `wasm/libc_stubs.c` or in Blood's own runtime.
  One that calls back needs a wrapper by hand, as in `wasm/save_copy.c`.

## Table and OCR models
- LlamaIndex's weights (OCRia-nano) aren't open source. Never add them, their config, their lists of characters or their
  output to the repository, and don't add a command that downloads them. `scripts/make_table_model.py` and
  `scripts/make_ocria_models.py` make those for the checks.
- `program/onnx_library.blood` finds the functions of ONNX Runtime by their place in its table (API version 8). Check a new
  one against `onnxruntime_c_api.h`. Tests use the layer `OnnxRuntime.Missing`.

## Packages
- An option or field that is new in `config.blood` or the results also needs its place in `library_json.blood` and both
  packages (`_config.py`, `parser.py`, `types.py`, `_results.py`; `types.ts`, `config.ts`, `convert.ts`).

## Office files
- Word, Excel and PowerPoint files are read without LibreOffice for Markdown and text (`office_direct.blood` decides,
  `word_document.blood`, `workbook.blood` and `slides.blood` read), unless an option needs pages. Pass `--office-reader libreoffice` to compare them with LiteParse. Its output has no LiteParse to
  match: its tests and [ARCHITECTURE.md](ARCHITECTURE.md) say what it should be.
- These files may come from anyone. Everything unpacked is counted by `ZipPackage.spend`, and work that grows with the
  square of a sheet's size needs a limit. A file that isn't understood is `Unreadable`, and LibreOffice tries it.
- Anything that a file names once and uses often, such as a link, a label or a string, can fill memory from a few KB. Count
  what is written with `check_written` while it is made, not afterwards.

## Pictures
- They may come from anyone. Check a size that a file claims before taking memory for it (`MOST_PICTURE_BYTES`), and with
  arithmetic that can't overflow, as Blood stops the program then.
- `scripts/build_resvg.sh` pins resvg and two of its parts to LiteParse's versions. Change them together with the reference. It also
  adds `bloodparse_block_linked_files`, which keeps SVG files from showing other files. Doug chose that as the default.

## Porting
- An option that needs a part not ported yet is refused by `check_ported` in `parser.blood`; take it out there
  when the part lands.
- Reference: https://github.com/run-llama/liteparse at commit 4ba3c654a1177ed95095e466ad752c1296e0540b.
- Port behaviour, including odd cases, and port the matching Rust unit tests with it. Bugs of LiteParse that are fixed
  here on purpose are in `DIFFERENCES.md`; list each new one there, with a test of its own.
- Start each ported file with a comment naming its Rust source file.
- `number_tables.blood` isn't ported: it finds tables of numbers on the whole page, before the ported rules, and
  `reads_better` decides which of the two is used. Doug wants the best output, also where it differs from LiteParse's. A
  change there needs `scripts/accuracy.py` before and after, on pages it wasn't made on too, and a look at real contracts.
- `fixtures/expected` is LiteParse's own output (`--no-ocr`), and `fixtures/items` what it reads before
  layout (made with `scripts/dump_items.rs`); `fixtures/layout` is the pages after layout, gzipped (made with
  `scripts/dump_layout.rs`). `fixtures/signals` is what its Markdown text rules say (made with
  `scripts/dump_signals.rs`). `fixtures/text_tables` is the tables without drawn lines (made with
  `scripts/dump_text_tables.rs`) and `fixtures/ruled_tables` those with (made with
  `scripts/dump_ruled_tables.rs`), each with a generated PDF of its own. `fixtures/extras` is its extras, image
  digests and metadata for generated PDFs (saved with `scripts/compare_extras.py --save`). `fixtures/markdown` is its
  Markdown (`--no-ocr`) for `made_up_pages.pdf` there and for the generated PDFs of the other checks. `fixtures/screenshots`
  is digests of its pictures of pages (saved with `scripts/compare_screenshots.py --save`). `fixtures/shapes`
  is its output for fonts it doesn't trust, with a made-up glyph database (from `scripts/dump_shapes.rs`).
  `fixtures/complexity` is its `is-complex` output for every PDF here, with generated PDFs that have every reason for
  OCR (saved with `scripts/compare_complexity.py --save`).
  `fixtures/ocr_merge` is made-up pages and OCR results with what LiteParse makes of them (from
  `scripts/dump_ocr_merge.rs`), and an invoice from its tests.
  `fixtures/ocr` is what LiteParse sends to the stand-in OCR server and what it makes of the answers (saved with
  `scripts/compare_ocr.py --save`).
  `fixtures/table_model` is what LiteParse makes of some PDFs here with table models that have made-up weights (saved
  with `scripts/compare_table_model.py --save`).
  `fixtures/tesseract` is its output with built-in OCR (saved with `scripts/compare_tesseract.py --save`).
  `fixtures/office` is what LiteParse asks the stand-in for LibreOffice, what it makes of the answers, and the types it
  takes made-up files for (saved with `scripts/compare_office.py --save`).
  `fixtures/blocks` is its layout blocks for every PDF here (saved with `scripts/compare_blocks.py --save`).
  `fixtures/wasm` is digests of what LiteParse's WebAssembly package gives (saved with `scripts/compare_wasm.mjs --save`).
  `fixtures/pictures` is made-up picture files (from `scripts/make_pictures.py`) and what LiteParse makes of them (saved
  with `scripts/compare_pictures.py --save` and `scripts/dump_picture_pdf.rs`).
  Never edit any of them to make a check pass.
- `fixtures/ocria` is what LiteParse reads with the made-up models of `scripts/make_ocria_models.py` (saved with
  `scripts/compare_ocria.py --save`).
- `tessdata_files.blood` is written by `scripts/gen_tessdata_files.py`. The settings in `scripts/build_tesseract.sh` are
  those of the crate tesseract-rs; others can change what is read. `scripts/tesseract_lines.patch` changes Tesseract itself,
  with the same results, and bloodparse doesn't link against a Tesseract built without it.
- `fixtures/fixed` is what `./bp` gives where a bug that is fixed here, or a table read better, changes a saved result,
  for those inputs only, and eight checks use it in place of LiteParse's, `scripts/compare.py` for Markdown only. Add to
  it (`--save-fixed` of the check, by name) only for a fix listed in `DIFFERENCES.md` that Doug has agreed to, after
  looking at each difference; never to make a check pass.
- `tables.blood` is written by `scripts/gen_tables.py`, which needs `rustc`, `file_signatures.blood` by
  `scripts/gen_signatures.py`, and `bidi_tables.blood` by `scripts/gen_bidi_tables.py`. Text rules work on
  `Vec<u32>` characters, where the Rust counts bytes.
- The reference builds with `cargo build --release -p liteparse --no-default-features`, with
  `PDFIUM_LIB_PATH` and `PDFIUM_INCLUDE_PATH` set to the full paths of `vendor/lib` and `vendor/include`. For
  `scripts/compare_tesseract.py`, add `--features tesseract`, and for `scripts/compare_ocria.py`, `--features ocria-nano`.
