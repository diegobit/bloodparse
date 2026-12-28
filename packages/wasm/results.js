// The module's answers as LiteParse's package gives them. library_json.blood writes them.

/** Whole numbers that can have more digits than an f32 keeps. */
const WHOLE = new Set([
  "char_codes", "content_length", "field_flags", "marked_content_ids", "mcid", "object_number", "permissions",
  "raw_file_size", "size", "text_item_indices",
]);

/** What the module leaves out where LiteParse gives an empty list or `undefined`, by the list or object it is in. */
const MISSING = {
  annotations: () => ({ quadpointRects: [] }),
  roots: () => ({ attributes: new Map() }),
  children: () => ({ attributes: new Map() }),
  vector_graphics: () => ({ shapes: [], lines: [], figures: [] }),
  shapes: () => ({ strokeColor: undefined, fillColor: undefined }),
  lines: () => ({ strokeWidth: undefined, strokeColor: undefined, fillColor: undefined }),
  images: () => ({ path: undefined, duplicateOf: undefined }),
  complexity: () => ({ layout: undefined }),
  form_fields: () => ({
    objectNumber: undefined, name: undefined, alternateName: undefined, value: undefined, exportValue: undefined,
    controlCount: undefined, controlIndex: undefined, checked: undefined, rect: undefined, options: [],
    selectedOptions: [],
  }),
};

const camel = (name) => name.replace(/_([a-z0-9])/g, (_, c) => c.toUpperCase());

/**
 * With names in camel case, and an f32 widened to the number nearest it, which LiteParse gives: the JSON has the
 * shortest digits that stand for it. `name` is what `value` is called where it is from.
 */
function convert(value, name) {
  if (value === null) return undefined;
  if (typeof value === "number") return WHOLE.has(name) ? value : Math.fround(value);
  if (Array.isArray(value)) return value.map((v) => convert(v, name));
  if (typeof value !== "object") return value;
  if (name === "attributes") return new Map(Object.entries(value).map(([key, v]) => [key, convert(v)]));
  const out = Object.hasOwn(MISSING, name) ? MISSING[name]() : {};
  for (const [key, v] of Object.entries(value)) {
    if (key === "char_codes" && v.length === 0) continue;
    out[camel(key)] = convert(v, key);
  }
  return out;
}

export function toPage(page) {
  return convert(page, "pages");
}

export function toComplexity(stats) {
  return convert(stats, "complexity");
}

/** `files` has the bytes of the images, then those of the screenshots, one after the other. */
export function toResult(result, files) {
  // LiteParse's package leaves the bookmarks out
  const { outline: _, ...rest } = result;
  const out = convert(rest, "result");
  let at = 0;
  const take = (item, name) => {
    item[name] = files.slice(at, at + item.size);
    at += item.size;
    delete item.size;
  };
  const originals = new Map();
  for (const image of out.images) {
    take(image, "bytes");
    // an image that is there again has its bytes only once in the answer
    if (image.duplicateOf === undefined) originals.set(image.id, image.bytes);
    else image.bytes = originals.get(image.duplicateOf)?.slice() ?? image.bytes;
  }
  for (const shot of out.screenshots) take(shot, "imageBytes");
  return out;
}

export function toBatchResult(startPage, endPage, result, files) {
  return { startPage, endPage, result: toResult(result, files) };
}
