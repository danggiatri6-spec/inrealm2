import { defineConfig } from "vite";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
export default defineConfig({
  root: path.join(here, "src"),
  base: "./",
  publicDir: path.join(here, "assets"),
  build: {
    outDir: path.join(here, "dist-renderer"),
    emptyOutDir: true
  }
});
