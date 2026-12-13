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
        "Comments are not allowed. Delete it, file an issue for the hack it excuses, or move the decision to docs/adr (see the /delete-comment skill).",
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
