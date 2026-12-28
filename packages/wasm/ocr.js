// OCR by the caller's engine, between a parse that found the pages that need it and the one that uses the answers.

/**
 * Has `engine` read the waiting pages, at most `num_workers` at once; each has one picture in memory. Gives what
 * became of each, in the order of the pages. `onPage` gets the pages that were read, as they come.
 */
export async function runOcr({ instance, config, engine, data, waiting, onPage }) {
  const outcomes = [];
  let next = 0;
  let stopped = false;
  const work = async () => {
    while (!stopped && next < waiting.length) {
      const at = next++;
      const { result: picture, files } = instance.request({ op: "picture", config, waiting: waiting[at] }, data);
      // it couldn't be rendered, and the options say to go on
      if (picture === null) continue;
      const outcome = { ...picture, ...(await recognize(engine, files, picture, config.ocr_language)) };
      if (stopped) return;
      outcomes[at] = outcome;
      if (onPage && outcome.error === undefined) {
        const page = instance.request({ op: "preview", config, waiting: waiting[at], outcomes: [outcome] }, EMPTY).result;
        try {
          onPage(page);
        } catch (e) {
          throw new Error(`onOcrPage failed: ${describe(e)}`, { cause: e });
        }
      }
    }
  };
  try {
    await Promise.all(Array.from({ length: Math.min(config.num_workers, waiting.length) }, work));
  } finally {
    stopped = true;
  }
  return outcomes.filter((o) => o !== undefined);
}

const EMPTY = new Uint8Array(0);

function describe(e) {
  return typeof e === "string" ? JSON.stringify(e) : String(e);
}

/** What the engine reads in a picture, or why it failed. */
async function recognize(engine, png, { width, height }, language) {
  const failed = (why) => ({ error: `ocrEngine.recognize ${why}` });
  if (typeof engine?.recognize !== "function") return failed("is not a function");
  let answer;
  try {
    answer = engine.recognize(png, width, height, language);
  } catch (e) {
    return failed(`threw: ${describe(e)}`);
  }
  if (typeof answer?.then !== "function") return failed("did not return a Promise");
  try {
    answer = await answer;
  } catch (e) {
    return failed(`rejected: ${describe(e)}`);
  }
  try {
    return { results: Array.from(answer, readResult) };
  } catch (e) {
    return failed(`result decode failed: ${describe(e)}`);
  }
}

function readResult(r) {
  if (typeof r?.text !== "string") throw new Error("`text` must be a string");
  const out = { text: r.text, bbox: numbers(r.bbox, 4, "bbox"), confidence: number(r.confidence, "confidence") };
  if (r.polygon != null) {
    const corners = Array.from(r.polygon);
    if (corners.length !== 4) throw new Error("`polygon` must have 4 corners");
    out.polygon = corners.map((c) => numbers(c, 2, "polygon"));
  }
  return out;
}

function numbers(list, count, name) {
  const out = Array.from(list ?? [], (n) => number(n, name));
  if (out.length !== count) throw new Error(`\`${name}\` must have ${count} numbers`);
  return out;
}

function number(n, name) {
  const v = Math.fround(n);
  if (typeof n !== "number" || !Number.isFinite(v)) throw new Error(`\`${name}\` must be a number`);
  return v;
}
