//! Writes what LiteParse's Markdown text rules say about a document, its pages and each line, for
//! `scripts/compare_signals.py`: a line of JSON for the document, then one per page.
//!
//! The rules are private, so in a LiteParse checkout:
//! - copy this file to `crates/liteparse/src/markdown_layout/dump_signals.rs`, and add
//!   `mod dump_signals; pub use dump_signals::dump_signals;` to `mod.rs` there
//! - in `tables.rs`, put `pub(super)` before `fn is_alpha_dominant`, `is_column_label_row`,
//!   `is_value_like`, `split_words_at_x_anchors` and `split_text_at_x_anchors`
//! - copy `scripts/dump_layout.rs` to `crates/liteparse/examples/dump_signals.rs`, with
//!   `liteparse::markdown_layout::dump_signals(&pages, &stages::outline(&doc));` in place of its
//!   `for` loop, and build and run that as it says, always with a second argument.
use std::collections::HashSet;

use serde_json::{Value, json};

use super::blocks::{Block, Cell};
use super::{classify, headings, hr, inline, lists, paragraphs, repetition, tables};
use crate::types::{OutlineTarget, ParsedPage, ProjectedLine};

pub fn dump_signals(pages: &[ParsedPage], outline: &[OutlineTarget]) {
    let body = headings::compute_body_size(pages);
    let sizes = headings::build_heading_map(pages, body);
    let running = repetition::compute_header_footer_set(pages);
    let mut keys: Vec<&String> = running.iter().collect();
    keys.sort();
    let map: Vec<Value> = sizes.iter().map(|(s, l)| json!({"size": s, "level": l})).collect();
    println!("{}", json!({"body_size": body, "heading_sizes": map, "running": keys}));
    for page in pages {
        println!("{}", page_signals(page, body, &sizes, &running, outline));
    }
}

fn sorted(set: HashSet<usize>) -> Vec<usize> {
    let mut v: Vec<usize> = set.into_iter().collect();
    v.sort();
    v
}

fn page_signals(
    page: &ParsedPage,
    body: f32,
    sizes: &[(f32, u8)],
    running: &HashSet<String>,
    outline: &[OutlineTarget],
) -> Value {
    let lines = &page.projected_lines;
    let own: Vec<OutlineTarget> = outline
        .iter()
        .filter(|o| o.page_index >= 0 && o.page_index as usize + 1 == page.page_number)
        .cloned()
        .collect();
    let rows: Vec<Vec<Cell>> = lines
        .iter()
        .map(|l| tables::split_cells(l).iter().map(|c| Cell::from(c.text.as_str())).collect())
        .collect();
    let run = tables::TableRun {
        start: 0,
        end: lines.len(),
        body_start: 0,
        block: Block::Table { header: None, rows },
        interstitials: Vec::new(),
        bbox: None,
        item_indices: Vec::new(),
        filled_without_merges: None,
    };
    // paragraphs, each from the lines that continue one another, and one text of all lines
    let mut paras: Vec<paragraphs::ParaAccum> = Vec::new();
    let mut all = String::new();
    for (i, line) in lines.iter().enumerate() {
        inline::append_inline_continuation(&mut all, &line.text, &inline::render_line_inline(line));
        if i == 0 || !paragraphs::continues_paragraph(&lines[i - 1], line) {
            paras.push(paragraphs::ParaAccum {
                raw: String::new(),
                inline: String::new(),
                last: line.clone(),
                uniform: None,
                bbox: None,
                item_indices: Vec::new(),
            });
        }
        paragraphs::append_to_paragraph(paras.last_mut().unwrap(), line);
    }
    let paras: Vec<Value> = paras
        .iter()
        .map(|p| {
            json!({
                "raw": p.raw, "inline": p.inline, "bbox": p.bbox, "items": p.item_indices,
                "is_uniform": p.uniform.is_some(),
                "bold": p.uniform.is_some_and(|u| u.0), "italic": p.uniform.is_some_and(|u| u.1),
            })
        })
        .collect();
    json!({
        "page_number": page.page_number,
        "chrome": sorted(repetition::detect_single_page_chrome(page, body)),
        "margin_numbers": sorted(repetition::detect_margin_line_numbers(page, body)),
        "rules": hr::detect_horizontal_rules(page),
        "is_toc": headings::page_is_toc(page),
        "listed": sorted(lists::detect_ordered_list_lines(lines, &HashSet::new())),
        "is_turned": classify::rotated_text_is_content(page),
        "text_kept": tables::run_text_kept(&run, lines),
        "paragraphs": paras,
        "all_text": all,
        "lines": (0..lines.len()).map(|i| line_signals(page, i, sizes, running, &own)).collect::<Vec<_>>(),
    })
}

fn line_signals(
    page: &ParsedPage,
    i: usize,
    sizes: &[(f32, u8)],
    running: &HashSet<String>,
    outline: &[OutlineTarget],
) -> Value {
    let line = &page.projected_lines[i];
    let prev: Option<&ProjectedLine> = i.checked_sub(1).map(|p| &page.projected_lines[p]);
    let next = page.projected_lines.get(i + 1);
    let text = line.text.as_str();
    let place = |exclude: Option<&OutlineTarget>| {
        headings::outline_heading_match(line, page.page_height, outline, text, exclude)
    };
    let at = |o: Option<&OutlineTarget>| o.map(|o| outline.iter().position(|e| std::ptr::eq(e, o)));
    let marker = lists::parse_list_marker(text);
    let lettered = lists::split_ordered_marker_for_emit(text);
    let rest = marker.as_ref().map(|m| m.2.to_string());
    let label: Vec<Cell> = text.split_whitespace().map(Cell::from).collect();
    let pieces = tables::line_pieces(line);
    let anchors: Vec<f32> = prev
        .map(|p| tables::line_pieces(p).iter().skip(1).map(|p| p.x).collect())
        .unwrap_or_default();
    let split = |gutter: bool| -> Vec<Option<Vec<String>>> {
        pieces.iter().map(|p| tables::split_words_at_x_anchors(&p.words, &anchors, 6.0, gutter)).collect()
    };
    json!({
        "inline": inline::render_line_inline(line),
        "style": inline::line_uniform_style(line).map(|s| json!({
            "bold": s.bold, "italic": s.italic, "mono": s.mono, "strike": s.strike,
            "underline": s.underline, "sup": s.sup, "sub": s.sub,
        })),
        "is_bold": inline::line_all_bold(line),
        "starts_bold": inline::line_starts_bold(line),
        "marker": marker.as_ref().map(|m| json!({
            "ordered": m.0, "marker": m.1, "rest": m.2, "item": inline::render_list_item_text(line, &m.1, m.2),
        })),
        "lettered": lettered.map(|m| json!({
            "ordered": true,
            "marker": m.0, "rest": m.1, "item": inline::render_list_item_text(line, &m.0, &m.1),
        })),
        "is_caption": headings::is_caption_line(text),
        "is_attribution": headings::is_attribution_line(text),
        "is_section_number": headings::is_section_number_prefix(text.split_whitespace().next().unwrap_or("")),
        "toc_number": headings::toc_entry_arabic_number(text),
        "is_toc_entry": headings::looks_like_toc_entry(text),
        "is_toc_title": headings::is_toc_title(text),
        "is_bold_heading": headings::looks_like_bold_heading(line, prev, next),
        "is_numbered_heading": rest.is_some_and(|r| headings::looks_like_numbered_bold_heading(line, &r, prev)),
        "size_level": headings::heading_level_for(headings::heading_size_of(line), sizes),
        "tag_level": headings::struct_heading_level(line, &page.struct_nodes),
        "bookmark": at(place(None)).flatten().map(|k| k + 1),
        "next_bookmark": place(None).and_then(|o| at(place(Some(o))).flatten()).map(|k| k + 1),
        "title": headings::normalize_outline_text(text),
        "repeated_as": repetition::normalize_for_repetition(text),
        "is_turned": classify::is_rotated_line(line),
        "is_header": repetition::is_running_header(line, page, running),
        "is_footer": repetition::is_running_footer(line, page, running),
        "continues": prev.map(|p| json!({
            "paragraph": paragraphs::continues_paragraph(p, line),
            "heading": paragraphs::continues_heading(p, line),
            "item": paragraphs::continues_list_item(p, line),
            "word": paragraphs::continues_hyphen_wrap(p, line),
        })),
        "ends_sentence": paragraphs::ends_sentence_final(text),
        "ends_hyphenated": paragraphs::ends_hyphenated(text),
        "ends_open_hyphen": paragraphs::ends_open_hyphen(text),
        "cell_text": tables::escape_table_cell(text),
        "is_label": tables::is_alpha_dominant(text),
        "is_value": tables::is_value_like(text),
        "is_label_row": tables::is_column_label_row(&label),
        "items": tables::line_items_in_reading_order(line),
        "cells": tables::split_cells(line).iter().map(|c| json!({
            "x": c.start_x, "end": c.end_x, "text": c.text, "bold": c.bold, "items": c.text_item_indices,
            "edges": c.item_x_ranges.iter().flat_map(|r| [r.0, r.1]).collect::<Vec<_>>(),
        })).collect::<Vec<_>>(),
        "pieces": pieces.iter().map(|p| json!({
            "x": p.x, "end": p.end_x, "text": p.text, "item": p.item_index.map(|k| k + 1), "words": p.words.len(),
        })).collect::<Vec<_>>(),
        "by_words": split(false),
        "by_gaps": split(true),
        "by_place": tables::split_text_at_x_anchors(text, line.bbox.x, line.bbox.width, &anchors),
    })
}
