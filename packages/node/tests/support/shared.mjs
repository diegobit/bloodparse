// Shared by all tests. They load the package by its own name, so through `exports` in package.json. The tests of the
// packed package run in a copy of this folder beside it, with BLOODPARSE_FIXTURES naming fixtures.
import { once } from "node:events";
import { readFileSync } from "node:fs";
import { createServer } from "node:net";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

export const FIXTURES =
  process.env.BLOODPARSE_FIXTURES ?? fileURLToPath(new URL("../../../../fixtures", import.meta.url));
export const pdf = (name) => join(FIXTURES, "pdf", `${name}.pdf`);
export const expected = (folder, name) => readFileSync(join(FIXTURES, folder, name), "utf8");
export const PUNCTUATION = resolve(FIXTURES, "../packages/fixtures/typographic-punctuation.pdf");
export const QUIET = { ocrEnabled: false, quiet: true };

/** Options with which a parse of `scan` never ends: the OCR server takes the request and says nothing. */
export async function neverAnswers(t) {
  const sockets = new Set();
  const server = createServer((socket) => {
    sockets.add(socket);
    socket.on("error", () => {});
  });
  server.listen(0, "127.0.0.1");
  await once(server, "listening");
  t.after(() => {
    for (const socket of sockets) socket.destroy();
    server.close();
  });
  const ocrServerUrl = `http://127.0.0.1:${server.address().port}`;
  return { options: { ocrServerUrl, quiet: true }, scan: pdf("receipt_scan") };
}

/** A file about a process, or undefined when that has gone, which can also happen while the file is read. */
export function readProcess(file) {
  try {
    return readFileSync(file, "utf8");
  } catch (e) {
    if (e.code === "ENOENT" || e.code === "ESRCH") return undefined;
    throw e;
  }
}

/** The process numbers of the programs that this process runs. */
export function programs() {
  const children = readFileSync(`/proc/self/task/${process.pid}/children`, "utf8");
  return children.split(" ").filter((pid) => pid !== "" && readProcess(`/proc/${pid}/comm`) === "bloodparse\n");
}

/** Waits until no program is left, and fails after some seconds. */
export async function noProgramLeft() {
  for (let i = 0; i < 500 && programs().length > 0; i++) await new Promise((done) => setTimeout(done, 10));
  if (programs().length > 0) throw new Error(`still running: ${programs()}`);
}
