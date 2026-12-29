//! Writes facts about the pictures LiteParse makes of pages, as lines of JSON, for
//! `scripts/compare_screenshots.py`: the screenshots of a parse with form fields and solid
//! rectangles, then each page as an OCR engine reads it at 300 dpi, with the specks taken off scans.
//!
//! Copy it to `crates/liteparse/examples/` in a LiteParse checkout, add `sha2` to that crate's
//! dev-dependencies if it isn't there, build it with docs/checks.md's command plus
//! `--example dump_screenshots`, and run it with `LD_LIBRARY_PATH=vendor/lib`.
use liteparse::{LiteParse, LiteParseConfig, ocr::OcrImage, ocr_merge::OcrRenderOptions, stages, types::PdfInput};
use sha2::{Digest, Sha256};
fn digest(data: &[u8]) -> String {
    Sha256::digest(data).iter().map(|b| format!("{b:02x}")).collect()
}
#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let path = std::env::args().nth(1).unwrap();
    let c = LiteParseConfig {
        ocr_enabled: false, quiet: true, extract_form_fields: true, extract_screenshots: true,
        detect_screenshot_rects: true, render_form_fields: true, ..Default::default()
    };
    for s in LiteParse::new(c.clone()).parse_input(PdfInput::Path(path.clone())).await?.screenshots {
        println!("{}", serde_json::to_string(&serde_json::json!({"page": s.page_num, "width": s.width, "height": s.height,
            "png": digest(&s.image_bytes), "is_solid_fill": s.is_solid_fill, "rects": s.rects}))?);
    }
    let lp = LiteParse::new(LiteParseConfig { extract_form_fields: false, ..c });
    let lib = pdfium::Library::init();
    let input = PdfInput::Path(path);
    let mut pages = {
        let doc = stages::open(&lib, &input, None, &[])?;
        stages::extract(&doc, &lp.extract_request(None, usize::MAX))?.pages
    };
    // without native text nothing is masked, and a page is rendered as it is displayed
    for p in &mut pages { p.text_items.clear(); p.auto_upright_turns = 0; }
    let doc = stages::open(&lib, &input, None, &[])?;
    let selection = Some(pages.iter().map(|p| p.page_number as u32).collect());
    let mut options = OcrRenderOptions { dpi: 300.0, grayscale: true, selection, ..Default::default() };
    // a page at a time, so that a long document doesn't fill the memory
    options.max_rasters = 1;
    for i in 0..pages.len() {
        let mut facts = serde_json::json!({});
        for (name, grayscale) in [("gray", true), ("rgb", false)] {
            options.grayscale = grayscale;
            for r in stages::render_for_ocr(&doc, &pages, i, &options)?.0 {
                let OcrImage::Pixels { data, width, height, .. } = r.image else { unreachable!() };
                facts["page"] = r.page_number.into();
                facts["width"] = width.into();
                facts["height"] = height.into();
                facts["dpi"] = r.dpi.into();
                facts[name] = digest(&data).into();
            }
        }
        println!("{facts}");
    }
    Ok(())
}
