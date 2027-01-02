const rule = {
  meta: {
    type: "suggestion",
    docs: {
      description:
        "Disallow code comments. Delete them, file an issue for the hack they excuse, or record the decision in docs/adr.",
    },
    schema: [],
    messages: {
      noComment:
        "Comments and suppressions are not allowed. Delete it if it repeats the code. Fix the workaround it excuses, or propose an issue. Pin a decision with a test, or with docs/adr if no test can.",
    },
  },
  create(context) {
    return {
      Program() {
        for (const comment of context.sourceCode.getAllComments()) {
          if (comment.type === "Shebang") continue;
          context.report({ loc: comment.loc, messageId: "noComment" });
        }
      },
      TemplateElement(node) {
        if (node.value.raw.includes("<!--")) {
          context.report({ node, messageId: "noComment" });
        }
      },
    };
  },
};

export const plugin = {
  meta: { name: "no-comments" },
  rules: { "no-comments": rule },
};

export const config = {
  name: "no-comments",
  files: ["**/*.{ts,js}"],
  plugins: { comments: plugin },
  linterOptions: { noInlineConfig: true },
  rules: { "comments/no-comments": "error" },
};
