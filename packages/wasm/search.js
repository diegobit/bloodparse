// Finds a phrase in the text of a page. Ported from LiteParse crates/liteparse/src/search.rs.

const encoder = new TextEncoder();
/** LiteParse measures text in bytes. */
const size = (text) => encoder.encode(text).length;
const f32 = Math.fround;

/**
 * Finds `phrase` in the items, also where it goes on in the next ones. Each match is one item with the phrase as its
 * text, a box around all items it is in, and the font of the first.
 */
export function searchItems(items, options) {
  const { phrase = "", caseSensitive = false } = options ?? {};
  // an empty phrase would be in every item
  if (phrase === "") return [];
  const normalize = (s) => (caseSensitive ? s : s.toLowerCase());
  const wanted = normalize(phrase);
  const list = Array.from(items, (i) => ({
    text: i.text,
    x: f32(i.x),
    y: f32(i.y),
    width: f32(i.width),
    height: f32(i.height),
    fontName: i.fontName ?? undefined,
    fontSize: i.fontSize == null ? undefined : f32(i.fontSize),
  }));

  // items next to each other on a line are joined without a space
  const spaces = list.map((item, at) => {
    if (at === 0) return "";
    const before = list[at - 1];
    const fontSize = before.fontSize ?? item.fontSize ?? 12;
    const sameLine = Math.abs(f32(item.y - before.y)) < f32(fontSize * 0.5);
    const gap = f32(item.x - f32(before.x + before.width));
    return sameLine && gap <= f32(fontSize * f32(0.3)) ? "" : " ";
  });

  const results = [];
  let start = 0;
  while (start < list.length) {
    let text = "";
    let next = start + 1;
    for (let end = start; end < list.length; end++) {
      if (end > start) text += spaces[end];
      text += list[end].text;
      if (normalize(text).includes(wanted)) {
        // items at the start that aren't part of it
        let from = start;
        while (from < end) {
          const without = text.slice(list[from].text.length + spaces[from + 1].length);
          if (!normalize(without).includes(wanted)) break;
          text = without;
          from++;
        }
        results.push(merged(list.slice(from, end + 1), phrase));
        next = end + 1;
        break;
      }
      if (size(text) > size(wanted) * 2) break;
    }
    start = next;
  }
  return results;
}

function merged(items, text) {
  const x = Math.min(...items.map((i) => i.x));
  const y = Math.min(...items.map((i) => i.y));
  const right = Math.max(...items.map((i) => f32(i.x + i.width)));
  const bottom = Math.max(...items.map((i) => f32(i.y + i.height)));
  const { fontName, fontSize } = items[0];
  const out = { text, x, y, width: f32(right - x), height: f32(bottom - y), rotation: 0 };
  if (fontName !== undefined) out.fontName = fontName;
  if (fontSize !== undefined) out.fontSize = fontSize;
  return out;
}
