// Where the program `bloodparse` is, with the libraries it loads beside it.

import { existsSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

let found: string | undefined;

/** In a package of its own for each system, of which npm installs only the one that fits, or in this package, as
 * `scripts/build_packages.sh engine` leaves it. */
export function programPath(): string {
  return (found ??= findProgram());
}

function findProgram(): string {
  const here = fileURLToPath(new URL("../engine/bloodparse", import.meta.url));
  if (existsSync(here)) return here;
  const name = `@bloodparse/${process.platform}-${process.arch}`;
  let manifest: string;
  try {
    manifest = createRequire(import.meta.url).resolve(`${name}/package.json`);
  } catch {
    throw new Error(
      `bloodparse has no program for this system: the package ${name} isn't installed. There are programs for Linux on ` +
        "x86-64 with glibc 2.28 or later (not Alpine) and for macOS 15 or later on Apple Silicon. If this is one of them, " +
        "install again without --omit=optional or --no-optional.",
    );
  }
  return join(dirname(manifest), "engine", "bloodparse");
}
