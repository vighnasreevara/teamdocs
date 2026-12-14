/** Export a Tiptap document to Markdown (the one stretch feature: "Download .md"). */
import type { TiptapDoc, TiptapNode } from "./types";

function inline(nodes: TiptapNode[] = []): string {
  return nodes
    .map((n) => {
      if (n.type === "hardBreak") return "  \n";
      if (n.type !== "text") return "";
      let text = (n.text ?? "").replace(/([*_`\\])/g, "\\$1");
      const marks = new Set((n.marks ?? []).map((m) => m.type));
      if (marks.has("italic")) text = `*${text}*`;
      if (marks.has("bold")) text = `**${text}**`;
      if (marks.has("underline")) text = `<u>${text}</u>`;
      if (marks.has("strike")) text = `~~${text}~~`;
      return text;
    })
    .join("");
}

function block(node: TiptapNode, indent = ""): string {
  switch (node.type) {
    case "heading":
      return `${"#".repeat(Number(node.attrs?.level ?? 1))} ${inline(node.content)}`;
    case "paragraph":
      return inline(node.content);
    case "bulletList":
      return (node.content ?? []).map((li) => listItem(li, `${indent}- `, indent)).join("\n");
    case "orderedList": {
      const start = Number(node.attrs?.start ?? 1);
      return (node.content ?? []).map((li, i) => listItem(li, `${indent}${start + i}. `, indent)).join("\n");
    }
    case "blockquote":
      return (node.content ?? []).map((c) => `> ${block(c)}`).join("\n");
    case "horizontalRule":
      return "---";
    case "codeBlock":
      return "```\n" + (node.content ?? []).map((t) => t.text ?? "").join("") + "\n```";
    default:
      return inline(node.content);
  }
}

function listItem(item: TiptapNode, prefix: string, indent: string): string {
  const [first, ...rest] = item.content ?? [];
  const head = prefix + (first ? block(first, indent + "  ") : "");
  const tail = rest.map((c) => block(c, indent + "  ")).filter(Boolean);
  return [head, ...tail].join("\n");
}

export function toMarkdown(doc: TiptapDoc): string {
  return (doc.content ?? []).map((n) => block(n)).join("\n\n").replace(/\n{3,}/g, "\n\n").trim() + "\n";
}

export function safeFilename(title: string): string {
  return (title.replace(/[\\/:*?"<>|]+/g, " ").replace(/\s+/g, " ").trim() || "document").slice(0, 100);
}
