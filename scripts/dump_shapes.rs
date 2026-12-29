//! Makes a database of glyph shapes, in the format `LITEPARSE_FONT_DB_DIR` points to, out of every outline that
//! LiteParse asks about in some PDFs. Each shape gets a character that depends only on its key, so
//! the text is nonsense but the same for every program that finds the shape.
//!
//! Copy it to `crates/liteparse/examples/` in a LiteParse checkout, build it with docs/checks.md's
//! command plus `--example dump_shapes`, and run `dump_shapes OUT FILE...` with
//! `LD_LIBRARY_PATH=vendor/lib`. Prints how many shapes each file asked about.
use liteparse::{GlyphResolver, LiteParse, LiteParseConfig, types::PdfInput};
use std::{collections::BTreeMap, io::Write, sync::{Arc, Mutex}};

#[derive(Default)]
struct Recorder(Mutex<BTreeMap<[u8; 32], u32>>);

impl GlyphResolver for Recorder {
    fn resolve(&self, segments: &[(i32, f32, f32)]) -> Option<String> {
        let mut bytes = Vec::new();
        for (kind, x, y) in segments {
            bytes.extend(kind.to_le_bytes());
            bytes.extend(x.to_le_bytes());
            bytes.extend(y.to_le_bytes());
        }
        let key = *blake3::hash(&bytes).as_bytes();
        self.0.lock().unwrap().insert(key, character(&key));
        None
    }
}

/// Mostly letters, with the odd cases a reader has to get right.
fn character(key: &[u8; 32]) -> u32 {
    const ODD: [u32; 24] = [
        0, 7, 0x0A, 0x20, 0x85, 0xA0, 0xAD, 0x24, 0x2019, 0xB5, 0x0301, 0x05D0, 0x0644, 0xFB00, 0xFB01, 0xFB03, 0xFB06,
        0x4E2D, 0xD800, 0xE001, 0xF0A7, 0xFFFD, 0x1D6FC, 0x110000,
    ];
    if key[20] < 200 { u32::from(b'A') + u32::from(key[21]) % 58 } else { ODD[usize::from(key[21]) % ODD.len()] }
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut args = std::env::args().skip(1);
    let out = std::path::PathBuf::from(args.next().expect("OUT"));
    std::fs::create_dir_all(&out)?;
    let shapes = Arc::new(Recorder::default());
    let config = LiteParseConfig { ocr_enabled: false, quiet: true, ..Default::default() };
    let parser = LiteParse::new(config).with_glyph_resolver(shapes.clone());
    for path in args {
        let before = shapes.0.lock().unwrap().len();
        let result = parser.parse_input(PdfInput::Path(path.clone())).await;
        let after = shapes.0.lock().unwrap().len();
        println!("{path}: {} new shapes{}", after - before, if result.is_err() { ", failed" } else { "" });
    }
    for (key, c) in shapes.0.lock().unwrap().iter() {
        let mut file = std::fs::File::options().append(true).create(true).open(out.join(format!("{:02x}{:02x}.msgpack", key[0], key[1])))?;
        let mut record = Vec::new();
        rmp::encode::write_array_len(&mut record, 2)?;
        rmp::encode::write_bin(&mut record, &key[..16])?;
        rmp::encode::write_uint(&mut record, u64::from(*c))?;
        file.write_all(&record)?;
    }
    Ok(())
}
