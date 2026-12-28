// Ported from the tests of LiteParse crates/liteparse/src/search.rs, with one more.
import { test } from "node:test";
import assert from "node:assert/strict";
import { searchItems } from "bloodparse";

const item = (text, x, y, width) =>
  ({ text, x, y, width, height: 12, fontName: "Arial", fontSize: 12, rotation: 0, words: [] });
const hello = [item("Hello World", 0, 0, 80)];

test("one item", () => {
  assert.deepEqual(searchItems([item("hello world", 0, 0, 80)], { phrase: "hello world" }).map((r) => r.text), ["hello world"]);
});

test("a phrase over several items", () => {
  // on the same line with gaps large enough to insert spaces
  const items = [item("0°C", 0, 0, 20), item("to", 30, 0, 12), item("70°C", 52, 0, 24)];
  const results = searchItems(items, { phrase: "0°C to 70°C" });
  assert.deepEqual(results.map(({ text, x, width }) => [text, x, width]), [["0°C to 70°C", 0, 76]]);
});

test("upper and lower case", () => {
  assert.equal(searchItems(hello, { phrase: "hello world" }).length, 1);
  assert.equal(searchItems(hello, { phrase: "hello world", caseSensitive: true }).length, 0);
});

test("no match, and an empty phrase", () => {
  assert.deepEqual(searchItems(hello, { phrase: "baz" }), []);
  assert.deepEqual(searchItems([item("alpha", 0, 0, 30), item("beta", 0, 20, 30)], { phrase: "" }), []);
});

test("several matches", () => {
  const items = [item("hello", 0, 0, 30), item("world", 0, 20, 30), item("hello", 0, 40, 30)];
  assert.equal(searchItems(items, { phrase: "hello" }).length, 2);
});

test("items that touch are joined without a space", () => {
  const items = [item("in", 0, 0, 10), item("voice", 10, 0, 20), item("no", 40, 0, 10)];
  assert.deepEqual(searchItems(items, { phrase: "voice no" }).map(({ x, width }) => [x, width]), [[10, 40]]);
  assert.equal(searchItems(items, { phrase: "INVOICE" }).length, 1);
});
