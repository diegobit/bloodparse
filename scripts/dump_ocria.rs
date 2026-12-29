//! Writes what LiteParse's OCR engine ocria-nano reads in pictures, as a line of JSON for each, for
//! `scripts/compare_ocria.py`.
//!
//! Copy it to `crates/liteparse/examples/` in a LiteParse checkout and build it with docs/checks.md's command plus
//! `--features ocria-nano --example dump_ocria`. Its arguments are pictures in the PPM or PGM format (P6 or P5, 8 bits),
//! after `tiling` or `native` for the settings of that name. `LITEPARSE_MODEL_DIR` and `ORT_DYLIB_PATH` say where the
//! models and ONNX Runtime are.
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let engine = liteparse::ocr::ocria::shared_engine()?;
    let (mut tiling, mut native) = (false, false);
    for arg in std::env::args().skip(1) {
        if arg == "tiling" || arg == "native" {
            tiling |= arg == "tiling";
            native |= arg == "native";
            continue;
        }
        let file = std::fs::read(&arg)?;
        // "P6 width height 255", each followed by one space or newline
        let mut fields = file.splitn(5, |b| b.is_ascii_whitespace());
        let _format = fields.next();
        let mut number = || std::str::from_utf8(fields.next().unwrap()).unwrap().parse::<u32>().unwrap();
        let (width, height, _most) = (number(), number(), number());
        let pixels = fields.next().unwrap();
        println!("{}", serde_json::to_string(&engine.run_with(pixels, width, height, tiling, native)?)?);
    }
    Ok(())
}
