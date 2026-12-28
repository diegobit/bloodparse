//! Writes the tables without drawn lines that LiteParse finds on each page, for
//! `scripts/compare_text_tables.py`: a line of JSON per page.
//!
//! The search is private, so in a LiteParse checkout:
//! - copy this file to `crates/liteparse/src/markdown_layout/dump_text_tables.rs`, and add
//!   `mod dump_text_tables; pub use dump_text_tables::dump_text_tables;` to `mod.rs` there
//! - in `tables.rs`, put `pub(super)` before `fn compute_line_pieces`, `rule_bands`,
//!   `try_detect_table_inferred`, `try_detect_table`, `try_detect_gutter_table` and
//!   `try_detect_description_list`
//! - copy `scripts/dump_layout.rs` to `crates/liteparse/examples/dump_text_tables.rs`, with
//!   `for p in &pages { liteparse::markdown_layout::dump_text_tables(p); }` in place of its `for`
//!   loop, and build and run that as it says, always with a second argument.
use serde_json::{Value, json};

use super::blocks::{Block, Cell};
use super::tables::{self, TableRun};
use crate::types::ParsedPage;

fn cell(c: &Cell) -> Value {
    json!({"text": c.text, "bbox": c.bbox, "items": c.text_item_indices})
}

fn cells(row: &[Cell]) -> Vec<Value> {
    row.iter().map(cell).collect()
}

fn run(r: &TableRun) -> Value {
    let (header, rows, plain) = match &r.block {
        Block::Table { header, rows } => (
            header.as_ref().map(|h| cells(h)),
            rows.iter().map(|r| cells(r)).collect(),
            None,
        ),
        Block::GridFallback { lines } => (None, Vec::new(), Some(lines)),
        other => panic!("{other:?}"),
    };
    json!({
        "start": r.start, "end": r.end, "body_start": r.body_start, "header": header, "rows": rows,
        "plain": plain, "between": cells(&r.interstitials), "bbox": r.bbox, "items": r.item_indices,
    })
}

pub fn dump_text_tables(page: &ParsedPage) {
    let lines = &page.projected_lines;
    let segs = tables::extract_rule_segments(&page.graphics);
    let bands: Vec<[f32; 2]> =
        tables::rule_bands(&segs, page.page_height).iter().map(|b| [b.0, b.1]).collect();
    let found = tables::detect_tables_banded(lines, &segs, page.page_height);
    let mut with_headers = tables::detect_tables(lines);
    tables::absorb_cross_region_headers(lines, &mut with_headers);
    let left_out: Vec<Vec<usize>> = found.iter().map(|r| tables::lines_left_out(r, lines)).collect();
    // what each way to find a table makes of a table that starts at each line
    let pieces = tables::compute_line_pieces(lines);
    let from: Vec<Value> = (0..lines.len())
        .map(|i| {
            let inferred = |two_row, two_col| {
                tables::try_detect_table_inferred(lines, &pieces, i, 0, two_row, two_col).map(|r| run(&r))
            };
            json!({
                "inferred": inferred(false, false),
                "two_rows": inferred(true, false),
                "two_columns": inferred(false, true),
                "by_first_row": tables::try_detect_table(lines, i, 0).map(|r| run(&r)),
                "gutters": tables::try_detect_gutter_table(lines, &pieces, i, lines.len()).map(|r| run(&r)),
                "labels": tables::try_detect_description_list(lines, i).map(|r| run(&r)),
            })
        })
        .collect();
    println!(
        "{}",
        json!({
            "page_number": page.page_number,
            "bands": bands,
            "tables": found.iter().map(run).collect::<Vec<_>>(),
            "left_out": left_out,
            "with_headers": with_headers.iter().map(run).collect::<Vec<_>>(),
            "count": tables::count_text_table_runs(lines),
            "from": from,
        })
    );
}
