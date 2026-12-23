import { defineConfig } from "vitest/config";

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
    rolldownOptions: { output: { codeSplitting: false, minify: true } },
  },
  test: {
    environment: "happy-dom",
    include: ["test/**/*.test.ts"],
  },
});
