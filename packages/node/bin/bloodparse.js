#!/usr/bin/env node
// The command `bloodparse`: runs the program itself.

import { spawn } from "node:child_process";
import { programPath } from "../dist/program.js";

let program;
try {
  program = programPath();
} catch (e) {
  console.error(`Error: ${e.message}`);
  process.exit(1);
}
const child = spawn(program, process.argv.slice(2), { stdio: "inherit" });
for (const signal of ["SIGINT", "SIGTERM", "SIGHUP"]) process.on(signal, () => child.kill(signal));
child.on("error", (e) => {
  console.error(`Error: ${e.message}`);
  process.exitCode = 1;
});
child.on("close", (code, signal) => {
  if (signal === null) {
    process.exitCode = code;
    return;
  }
  process.removeAllListeners(signal);
  process.kill(process.pid, signal);
});
