import { defineConfig } from "tsup";

export default defineConfig({
  entry: { lib: "src/lib.ts", program: "src/program.ts" },
  format: ["esm", "cjs"],
  platform: "node",
  target: "node18",
  outDir: "dist",
  clean: true,
  dts: true,
  sourcemap: true,
  // program.ts finds the program by `import.meta.url`, which CommonJS doesn't have
  shims: true,
});
