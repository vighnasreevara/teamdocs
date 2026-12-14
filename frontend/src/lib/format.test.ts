/** FR-03 client-side upload checks + display helpers. */
import { checkImportFile, initials, relativeTime } from "./format";

const file = (name: string, size: number) => new File([new Uint8Array(size)], name);

test("accepts .txt and .md under 1 MB and .docx under 5 MB", () => {
  expect(checkImportFile(file("notes.txt", 10))).toBeNull();
  expect(checkImportFile(file("README.MD", 10))).toBeNull();
  expect(checkImportFile(file("brief.docx", 4_000_000))).toBeNull();
  expect(checkImportFile(file("brief.docx", 5_000_001))).toMatch(/5 MB/);
});

test("rejects unsupported, empty and oversized files with a message", () => {
  expect(checkImportFile(file("deck.pdf", 10))).toMatch(/\.txt, \.md or \.docx/);
  expect(checkImportFile(file("big.txt", 1_000_001))).toMatch(/1 MB/);
  expect(checkImportFile(file("empty.md", 0))).toMatch(/empty/);
});

test("relative time", () => {
  const now = new Date("2026-12-13T12:00:00Z");
  expect(relativeTime("2026-12-13T11:59:40Z", now)).toBe("just now");
  expect(relativeTime("2026-12-13T11:50:00Z", now)).toBe("10 min ago");
});

test("initials", () => {
  expect(initials("Alice Johnson")).toBe("AJ");
  expect(initials("bob")).toBe("B");
});
