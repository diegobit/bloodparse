//! Writes LiteParse's pages after layout, as a line of JSON per page, for
//! `scripts/compare_layout.py`: as for text without, as for Markdown with a second argument (any).
//!
//! Copy it to `crates/liteparse/examples/` in a LiteParse checkout, build it with docs/checks.md's
//! command plus `--example dump_layout`, and run it with `LD_LIBRARY_PATH=vendor/lib`.
use liteparse::{config::LiteParseConfig, parser::LiteParse, stages, types::PdfInput};
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut a = std::env::args().skip(1);
    let path = a.next().unwrap();
    let full = a.next().is_some();
    let mut cfg = LiteParseConfig { ocr_enabled: false, quiet: true, ..Default::default() };
    if full {
        cfg.output_format = liteparse::config::OutputFormat::Markdown;
        cfg.extract_text_metadata = true;
        cfg.emit_word_boxes = true;
        cfg.extract_content_bounds = true;
    }
    let lp = LiteParse::new(cfg);
    let lib = pdfium::Library::init();
    let input = PdfInput::Path(path);
    let doc = stages::open(&lib, &input, None, &[])?;
    let out = stages::extract(&doc, &lp.extract_request(None, usize::MAX))?;
    let pages = if full { stages::project_for_markdown(out.pages) } else { stages::project(out.pages) };
    for p in &pages { println!("{}", serde_json::to_string(p)?); }
    Ok(())
}
