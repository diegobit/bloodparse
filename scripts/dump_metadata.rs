//! Writes the document metadata, creator and producer LiteParse gives its library callers, as a line
//! of JSON, for `scripts/compare_extras.py`.
//!
//! Copy it to `crates/liteparse/examples/` in a LiteParse checkout, build it with docs/checks.md's
//! command plus `--example dump_metadata`, and run it with `LD_LIBRARY_PATH=vendor/lib`.
use liteparse::{LiteParse, LiteParseConfig, types::PdfInput};
#[tokio::main]
async fn main() {
    for path in std::env::args().skip(1) {
        let c = LiteParseConfig { ocr_enabled: false, quiet: true, extract_document_metadata: true, extract_form_fields: true, ..Default::default() };
        match LiteParse::new(c).parse_input(PdfInput::Path(path.clone())).await {
            Ok(r) => println!("{}", serde_json::json!({"creator": r.creator, "producer": r.producer, "meta": r.doc_meta})),
            Err(e) => println!("{{\"error\":\"{e}\"}}"),
        }
    }
}
