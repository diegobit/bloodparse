// Runs calls of a Node package with LiteParse's interface and prints what they give, for compare_packages.py.
//
//   node scripts/dump_package.mjs LIB.js <CASES >RESULTS     one JSON value a line, both ways
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { createInterface } from "node:readline";
import { pathToFileURL } from "node:url";

const lib = await import(pathToFileURL(process.argv[2]).href);

/** With a digest in place of bytes, and without fields that are undefined. */
function describe(value) {
  if (value instanceof Uint8Array) {
    const kind = Buffer.isBuffer(value) ? "Buffer" : value.constructor.name;
    return `${kind} ${value.length} ${createHash("sha256").update(value).digest("hex")}`;
  }
  if (Object.is(value, -0)) return "-0";
  if (Array.isArray(value)) return value.map(describe);
  if (typeof value !== "object" || value === null) return value;
  const known = Object.keys(value).filter((key) => value[key] !== undefined);
  return Object.fromEntries(known.sort().map((key) => [key, describe(value[key])]));
}

async function run({ call, options, file, bytes, argument }) {
  if (call === "search") return lib.searchItems(argument.items, argument.options);
  const parser = new lib.LiteParse(options);
  try {
    if (call === "config") return parser.getConfig();
    if (call === "parsePages") return parser.parsePages(argument);
    const input = bytes ? readFileSync(file) : file;
    if (call === "parseBatches") {
      const batches = [];
      for await (const batch of parser.parseBatches(input, argument)) batches.push(batch);
      return batches;
    }
    return await parser[call](input, ...(argument === undefined ? [] : [argument]));
  } finally {
    parser.close();
  }
}

for await (const line of createInterface({ input: process.stdin })) {
  let result;
  try {
    result = { result: describe(await run(JSON.parse(line))) };
  } catch (e) {
    result = { error: e.message };
  }
  console.log(JSON.stringify(result));
}
