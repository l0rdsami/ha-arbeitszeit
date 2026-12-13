import js from "@eslint/js";
import tseslint from "typescript-eslint";
import { config as noComments } from "./eslint/no-comments.js";

export default tseslint.config(
  { ignores: ["node_modules", "../custom_components"] },
  js.configs.recommended,
  ...tseslint.configs.recommended,
  {
    rules: {
      "@typescript-eslint/no-unused-vars": [
        "error",
        { argsIgnorePattern: "^_" },
      ],
      "no-empty": ["error", { allowEmptyCatch: true }],
    },
  },
  noComments,
);
