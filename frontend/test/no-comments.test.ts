import { Linter } from "eslint";
import { describe, expect, it } from "vitest";
import { config } from "../eslint/no-comments.js";

const lint = (code: string) =>
  new Linter().verify(code.replaceAll("@@", "<!--"), [
    { files: ["**/*.js"], plugins: config.plugins, rules: config.rules },
  ]);

describe("no-comments", () => {
  it.each([
    ["const x = 1; // note", 1],
    ["/* note */ const x = 1;", 1],
    ["const t = html`<p>x</p>@@ note -->`;", 1],
    ["const t = html`<p>\n@@ note -->\n</p>`;", 1],
    ["const x = 'a // b'; const t = html`<p>x</p>`;", 0],
  ])("%s", (code, count) => {
    expect(lint(code)).toHaveLength(count);
  });
});
