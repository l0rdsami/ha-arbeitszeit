import { defineConfig } from "vitest/config";

// One self-contained ES module, committed under custom_components/arbeitszeit/frontend/.
// The same build serves the sidebar panel and (PR 10d) the Lovelace cards.
export default defineConfig({
  build: {
    outDir: "../custom_components/arbeitszeit/frontend",
    emptyOutDir: true,
    target: "es2022",
    lib: {
      entry: "src/main.ts",
      formats: ["es"],
      fileName: () => "arbeitszeit.js",
    },
    rollupOptions: { output: { inlineDynamicImports: true } },
  },
  test: {
    environment: "happy-dom",
    include: ["test/**/*.test.ts"],
  },
});
