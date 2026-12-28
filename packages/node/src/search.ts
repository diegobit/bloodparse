// Finds a phrase that can run over several text items. Ported from LiteParse crates/liteparse/src/search.rs. Nothing here
// needs Node.

import type { TextItem } from "./types.js";

export interface SearchItemsOptions {
  phrase: string;
  caseSensitive?: boolean;
}

// LiteParse counts in 32-bit numbers
const f32 = Math.fround;

/** What goes before each item: nothing after one that it touches on the same line, else a space. */
function separators(items: TextItem[]): string[] {
  return items.map((item, i) => {
    if (i === 0) return "";
    const previous = items[i - 1];
    const fontSize = f32(previous.fontSize ?? item.fontSize ?? 12);
    const sameLine = Math.abs(f32(f32(item.y) - f32(previous.y))) < f32(fontSize * 0.5);
    const gap = f32(f32(item.x) - f32(f32(previous.x) + f32(previous.width)));
    return sameLine && gap <= f32(fontSize * f32(0.3)) ? "" : " ";
  });
}

function merged(items: TextItem[], phrase: string): TextItem {
  let [x, y, right, bottom] = [Infinity, Infinity, -Infinity, -Infinity];
  for (const item of items) {
    x = Math.min(x, f32(item.x));
    y = Math.min(y, f32(item.y));
    right = Math.max(right, f32(f32(item.x) + f32(item.width)));
    bottom = Math.max(bottom, f32(f32(item.y) + f32(item.height)));
  }
  const { fontName, fontSize } = items[0];
  return {
    text: phrase,
    x,
    y,
    width: f32(right - x),
    height: f32(bottom - y),
    ...(fontName != null && { fontName }),
    ...(fontSize != null && { fontSize: f32(fontSize) }),
    fontIsBuggy: false,
    charCodes: [],
    trailingSpaceGenerated: false,
    rotation: 0,
    words: [],
  };
}

const encoder = new TextEncoder();
const bytes = (text: string) => encoder.encode(text).length;

/**
 * The places where the phrase stands, each as one item with the box around all the items it runs over. Items next to each
 * other are joined, with a space unless they touch.
 */
export function searchItems(items: TextItem[], options: SearchItemsOptions): TextItem[] {
  const { phrase } = options;
  if (phrase === "") return [];
  const normalize = (text: string) => (options.caseSensitive ? text : text.toLowerCase());
  const wanted = normalize(phrase);
  // LiteParse counts bytes
  const longest = 2 * bytes(wanted);
  const before = separators(items);
  const results: TextItem[] = [];
  let start = 0;
  while (start < items.length) {
    let next = start + 1;
    let combined = "";
    for (let end = start; end < items.length; end++) {
      if (end > start) combined += before[end];
      combined += items[end].text;
      if (normalize(combined).includes(wanted)) {
        // leave out items at the start that the match doesn't need
        let first = start;
        while (first < end) {
          const shorter = combined.slice(items[first].text.length + before[first + 1].length);
          if (!normalize(shorter).includes(wanted)) break;
          combined = shorter;
          first++;
        }
        results.push(merged(items.slice(first, end + 1), phrase));
        next = end + 1;
        break;
      }
      if (bytes(combined) > longest) break;
    }
    start = next;
  }
  return results;
}
