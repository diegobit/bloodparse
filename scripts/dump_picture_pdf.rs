//! Writes the PDF that LiteParse makes of each picture, for `scripts/compare_pictures.py`.
//!
//! Copy it to `crates/liteparse/examples/` in a LiteParse checkout and build it with docs/checks.md's command plus
//! `--example dump_picture_pdf`. `dump_picture_pdf OUT_DIR PICTURE...` writes OUT_DIR/NAME.pdf for each picture, or
//! OUT_DIR/NAME.error with the error's text.
use liteparse::image_pdf::image_to_pdf;
use std::path::Path;
fn main() -> std::io::Result<()> {
    let mut args = std::env::args().skip(1);
    let out = args.next().expect("OUT_DIR PICTURE...");
    for path in args {
        let name = Path::new(&path).file_name().unwrap().to_string_lossy().into_owned();
        let is_svg = Path::new(&path).extension().is_some_and(|e| e.eq_ignore_ascii_case("svg"));
        match image_to_pdf(std::fs::read(&path)?, is_svg) {
            Ok(pdf) => std::fs::write(format!("{out}/{name}.pdf"), pdf)?,
            Err(e) => std::fs::write(format!("{out}/{name}.error"), e.to_string())?,
        }
    }
    Ok(())
}
