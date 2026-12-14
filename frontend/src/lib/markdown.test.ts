/** Stretch: export to Markdown preserves headings, lists and marks. */
import { safeFilename, toMarkdown } from "./markdown";
import type { TiptapDoc } from "./types";

const t = (text: string, ...marks: string[]) => ({ type: "text", text, ...(marks.length ? { marks: marks.map((type) => ({ type })) } : {}) });
const p = (...content: object[]) => ({ type: "paragraph", content });
const li = (text: string) => ({ type: "listItem", content: [p(t(text))] });

test("converts headings, marks and both list types", () => {
  const doc = {
    type: "doc",
    content: [
      { type: "heading", attrs: { level: 1 }, content: [t("Plan")] },
      p(t("Some "), t("bold", "bold"), t(" and "), t("italic", "italic"), t(" and "), t("under", "underline")),
      { type: "bulletList", content: [li("a"), li("b")] },
      { type: "orderedList", attrs: { start: 3 }, content: [li("c"), li("d")] },
    ],
  } as TiptapDoc;
  expect(toMarkdown(doc)).toBe(
    "# Plan\n\nSome **bold** and *italic* and <u>under</u>\n\n- a\n- b\n\n3. c\n4. d\n",
  );
});

test("escapes markdown characters in text", () => {
  expect(toMarkdown({ type: "doc", content: [p(t("2*3 = 6_ok"))] } as TiptapDoc)).toBe("2\\*3 = 6\\_ok\n");
});

test("empty document gives a single newline", () => {
  expect(toMarkdown({ type: "doc", content: [{ type: "paragraph" }] })).toBe("\n");
});

test("safe filenames", () => {
  expect(safeFilename('Q4: plan/"draft"')).toBe("Q4 plan draft");
  expect(safeFilename("   ")).toBe("document");
});
