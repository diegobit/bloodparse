//! Writes what LiteParse makes of merging OCR results into pages, for `scripts/compare_ocr_merge.py`. The cases
//! come on stdin, as a line of JSON each: `pages`, `outcomes`, `fatal` and `words` (whether to give word boxes).
//!
//! Copy it to `crates/liteparse/examples/` in a LiteParse checkout and build it with docs/checks.md's command plus
//! `--example dump_ocr_merge`.
use liteparse::{config::ImageMode, stages, types::Page};
use std::io::{BufRead, Write};
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut out = std::io::BufWriter::new(std::io::stdout().lock());
    for line in std::io::stdin().lock().lines() {
        let case: serde_json::Value = serde_json::from_str(&line?)?;
        let mut pages: Vec<Page> = serde_json::from_value(case["pages"].clone())?;
        let outcomes = serde_json::from_value(case["outcomes"].clone())?;
        let done = stages::merge_ocr(&mut pages, outcomes, case["fatal"] == true, case["words"] == true);
        let mut parsed = stages::project_for_markdown(pages.clone());
        let signals = stages::document_signals(&parsed, true);
        let options = stages::BlockOptions { outline: &[], image_mode: ImageMode::Off, keep_headers_footers: true };
        let texts: Vec<String> = parsed
            .iter()
            .map(|p| stages::render_page_markdown(p, stages::extract_blocks(p, &signals, &options).as_deref()))
            .collect();
        stages::rotate_back_ocr_deskew(&mut parsed);
        // which items came from a faint place, as the JSON of an item leaves it out
        let faint: Vec<Vec<bool>> = pages.iter().map(|p| p.text_items.iter().map(|i| i.ocr_faint).collect()).collect();
        writeln!(
            out,
            "{{\"error\":{},\"merged\":{},\"faint\":{},\"parsed\":{},\"markdown\":{}}}",
            serde_json::to_string(&done.err().map(|e| e.to_string()))?,
            serde_json::to_string(&pages)?,
            serde_json::to_string(&faint)?,
            serde_json::to_string(&parsed)?,
            serde_json::to_string(&texts.join("\n\n-----\n\n"))?,
        )?;
    }
    Ok(())
}
