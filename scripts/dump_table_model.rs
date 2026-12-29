//! Writes what LiteParse's table model makes of each page of a PDF, as a line of JSON per page, for
//! `scripts/compare_table_model.py`: what the model reads, the tables, classes and blocks it gives,
//! and the page's lines after them.
//!
//! Copy it to `crates/liteparse/examples/` in a LiteParse checkout, build it with docs/checks.md's
//! command plus `--example dump_table_model`, and run it with `LD_LIBRARY_PATH=vendor/lib` on a PDF
//! and a model.
use liteparse::table_model::{features, load};
use liteparse::{config::LiteParseConfig, parser::LiteParse, stages, types::PdfInput};
use serde_json::json;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut a = std::env::args().skip(1);
    let path = a.next().unwrap();
    let net = load(std::path::Path::new(&a.next().unwrap())).expect("the model can't be read");
    let mut cfg = LiteParseConfig { ocr_enabled: false, quiet: true, ..Default::default() };
    cfg.output_format = liteparse::config::OutputFormat::Markdown;
    cfg.extract_text_metadata = true;
    cfg.emit_word_boxes = true;
    cfg.extract_content_bounds = true;
    let lp = LiteParse::new(cfg);
    let lib = pdfium::Library::init();
    let input = PdfInput::Path(path);
    let doc = stages::open(&lib, &input, None, &[])?;
    let out = stages::extract(&doc, &lp.extract_request(None, usize::MAX))?;
    let mut inputs = stages::layout_inputs(&doc, &out.pages, net, true);
    let mut read = std::collections::HashMap::new();
    for (n, i) in &inputs {
        let raw = features::render_raw(&doc.page(*n as i32 - 1)?);
        let (rules, img) = raw.map_or((None, None), |r| features::process_raster(&r, true, true));
        let units: Vec<_> = i.units.iter().map(|u| json!({
            "bx": u.bx, "pbox": u.pbox, "text": u.text, "h": u.h, "size": u.size, "bold": u.bold, "q": u.q,
            "minor": u.minor, "words": u.words,
        })).collect();
        // FNV-1a over the pixels
        let img = img.map(|m| json!([m.w, m.h, m.k,
            m.px.iter().fold(0x811c9dc5u32, |h, &p| (h ^ p as u32).wrapping_mul(16777619))]));
        read.insert(*n, json!({"wh": [i.wh.0, i.wh.1], "ocr": i.ocr, "units": units,
            "rules": rules.map(|r| json!([r.h, r.v])), "image": img}));
    }
    stages::mark_ocr_layout_inputs(&out.pages, &mut inputs);
    let (mut pages, signals) = stages::project_with_signals(out.pages, true);
    stages::run_layout_model(net, &mut pages, &inputs, &signals, 1);
    for p in &pages {
        let tables: Vec<_> = p.model_tables.iter().map(|t| json!({
            "bbox": t.bbox, "rows": t.grid.n_rows, "cols": t.grid.n_cols, "head": t.grid.head_rows,
            "cells": t.grid.cells.iter().map(|c| json!([c.r0, c.c0, c.r1, c.c1, c.text, c.bx])).collect::<Vec<_>>(),
        })).collect();
        let classes: Vec<_> = p.model_classes.iter().map(|c| json!([c.bbox, c.chars, c.probs])).collect();
        let blocks: Vec<_> = p.model_blocks.iter().map(|b| json!([b.bbox, b.class, b.text, b.prec])).collect();
        println!("{}", json!({
            "page": p.page_number, "read": read.get(&p.page_number), "tables": tables, "classes": classes,
            "blocks": blocks, "lines": p.projected_lines.iter().map(|l| json!([l.text, l.bbox])).collect::<Vec<_>>(),
        }));
    }
    Ok(())
}
