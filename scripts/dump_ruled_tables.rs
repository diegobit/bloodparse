//! Writes the tables with drawn lines that LiteParse finds on each page, as a line of JSON per
//! page, for `scripts/compare_ruled_tables.py`.
//!
//! The search is private, so in a LiteParse checkout:
//! - copy this file to `crates/liteparse/src/markdown_layout/dump_ruled_tables.rs`, and add
//!   `mod dump_ruled_tables; pub use dump_ruled_tables::dump_ruled_tables;` to `mod.rs` there
//! - copy `scripts/dump_layout.rs` to `crates/liteparse/examples/dump_ruled_tables.rs`, with
//!   `liteparse::markdown_layout::dump_ruled_tables(p)` in place of what its `for` loop does, and
//!   build and run that as it says, always with a second argument.
use serde_json::{Value, json};

use super::blocks::{Block, Cell};
use super::classify::table_block_is_prose;
use super::tables::{self, TableRun};
use crate::types::{ParsedPage, ProjectedLine};

fn cells(row: &[Cell]) -> Value {
    row.iter()
        .map(|c| {
            json!({
                "text": c.text, "bbox": c.bbox, "items": c.text_item_indices,
                "covered": c.covered, "header": c.header,
            })
        })
        .collect()
}

fn run(r: &TableRun) -> Value {
    let (header, rows) = match &r.block {
        Block::Table { header, rows } => {
            (header.as_deref().map(cells), rows.iter().map(|r| cells(r)).collect())
        }
        _ => (None, Vec::new()),
    };
    json!({
        "start": r.start, "end": r.end, "body_start": r.body_start, "bbox": r.bbox,
        "filled": r.filled_without_merges, "is_prose": table_block_is_prose(&r.block),
        "captions": cells(&r.interstitials), "header": header, "rows": rows,
    })
}

/// Lines below each other with two or more cells each. One that starts further right than the
/// first gets an empty cell in front.
fn guess_tables(lines: &[ProjectedLine]) -> Vec<TableRun> {
    let mut out = Vec::new();
    let mut rows: Vec<Vec<Cell>> = Vec::new();
    let mut start = 0;
    for i in 0..=lines.len() {
        let mut row: Vec<Cell> = match lines.get(i) {
            Some(l) => tables::split_cells(l).iter().map(|c| Cell::from(c.text.as_str())).collect(),
            None => Vec::new(),
        };
        if row.len() >= 2 {
            if rows.is_empty() {
                start = i;
            }
            if lines[i].bbox.x > lines[start].bbox.x + 5.0 {
                row.insert(0, Cell::default());
            }
            rows.push(row);
            continue;
        }
        let rows = std::mem::take(&mut rows);
        if rows.len() >= 2 {
            out.push(TableRun {
                start,
                end: i,
                body_start: start,
                block: Block::Table { header: None, rows },
                interstitials: Vec::new(),
                bbox: None,
                item_indices: Vec::new(),
                filled_without_merges: None,
            });
        }
    }
    out
}

pub fn dump_ruled_tables(page: &ParsedPage) {
    let lines = &page.projected_lines;
    let (w, h) = (page.page_width, page.page_height);
    let segs = tables::extract_rule_segments(&page.graphics);
    let find = |lines: &[ProjectedLine]| tables::detect_ruled_tables(lines, &segs, w, h);
    let runs = |found: &[TableRun]| -> Value { found.iter().map(run).collect() };
    let global: Value = tables::detect_ruled_tables_global(lines, &segs, w, h)
        .iter()
        .map(|(r, consumed)| json!({"run": run(r), "consumed": consumed}))
        .collect();
    let regions: Value =
        lines.chunk_by(|a, b| a.region_path == b.region_path).map(|l| runs(&find(l))).collect();
    println!(
        "{}",
        json!({
            "page_number": page.page_number,
            "rects": tables::validated_ruled_table_rects(lines, &page.graphics, w, h),
            "global": global,
            "whole": runs(&find(lines)),
            "regions": regions,
            "merged": runs(&tables::merge_table_runs(find(lines), guess_tables(lines))),
        })
    );
}
