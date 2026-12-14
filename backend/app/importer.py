"""Convert uploaded .txt / .md / .docx files into Tiptap (ProseMirror) JSON.

Safety: imported content only ever becomes schema nodes with text and marks.
Markdown is parsed line by line (never as HTML). .docx goes through mammoth to
HTML and then through an allow-list converter; unknown tags are reduced to
their text, scripts/styles are dropped, and links must be http(s)/mailto.

Markdown support (matches the editor's features):
  # .. ######  headings          - * +  bullet lists (nested by indentation)
  1. 1)        ordered lists     > quote   ``` fenced code   --- rule
  **bold** __bold__ *italic* _italic_ ~~strike~~ `code` [text](https://url)
"""

from __future__ import annotations

import io
import re
import zipfile
from html.parser import HTMLParser
from pathlib import PurePath

from .content import is_safe_href, validate_document
from .errors import PayloadTooLarge, Unprocessable, UnsupportedMediaType

TEXT_EXTENSIONS = (".txt", ".md", ".markdown")
DOCX_EXTENSIONS = (".docx",)
SUPPORTED_EXTENSIONS = TEXT_EXTENSIONS + DOCX_EXTENSIONS

TEXT_LIMIT = 1_000_000          # 1 MB for text formats
DOCX_LIMIT = 5_000_000          # 5 MB for .docx (zipped)
DOCX_MAX_UNZIPPED = 25_000_000  # zip-bomb guard
DOCX_MAX_ENTRIES = 2_000


def title_from_filename(filename: str) -> str:
    stem = PurePath(filename or "").stem
    if stem.startswith(".") or stem.lower() in {"", ".txt", ".md"}:
        stem = ""
    stem = " ".join(stem.replace("_", " ").replace("-", " ").split())
    return (stem or "Imported document")[:200]


def limit_for(filename: str) -> int:
    return DOCX_LIMIT if PurePath(filename or "").suffix.lower() in DOCX_EXTENSIONS else TEXT_LIMIT


def _ext(filename: str) -> str:
    return PurePath(filename or "").suffix.lower()


def check_upload(filename: str, data: bytes) -> str:
    ext = _ext(filename)
    if ext not in SUPPORTED_EXTENSIONS:
        raise UnsupportedMediaType(f"Unsupported file type '{ext or 'none'}'. Upload a .txt, .md or .docx file.")
    limit = limit_for(filename)
    if len(data) > limit:
        raise PayloadTooLarge(f"File is too large. The limit for {ext} files is {limit // 1_000_000} MB.")
    return ext


def decode_text(data: bytes) -> str:
    if b"\x00" in data:
        raise Unprocessable("This looks like a binary file. Upload a plain-text .txt or .md file.")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise Unprocessable("File is not valid UTF-8 text. Re-save it as UTF-8 and try again.")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if not text.strip():
        raise Unprocessable("File is empty.")
    return text


# Backwards-compatible helper used by tests: validate + decode a text upload.
def decode_upload(filename: str, data: bytes, max_bytes: int | None = None) -> str:
    ext = _ext(filename)
    if ext not in TEXT_EXTENSIONS:
        raise UnsupportedMediaType(f"Unsupported file type '{ext or 'none'}'. Upload a .txt or .md file.")
    if max_bytes is not None and len(data) > max_bytes:
        raise PayloadTooLarge("File is too large.")
    return decode_text(data)


# ---------------------------------------------------------------- inline marks

def _text(value: str, marks: list[dict] | None = None) -> dict:
    node: dict = {"type": "text", "text": value}
    if marks:
        node["marks"] = marks
    return node


_INLINE = re.compile(
    r"`(?P<code>[^`]+)`"
    r"|\[(?P<ltext>[^\]]+)\]\((?P<href>[^)\s]+)\)"
    r"|(?P<b>\*\*|__)(?P<btext>.+?)(?P=b)"
    r"|~~(?P<stext>.+?)~~"
    r"|(?<![\w*])(?P<i>[*_])(?!\s)(?P<itext>.+?)(?<!\s)(?P=i)(?![\w*])"
)


def parse_inline(line: str, marks: list[dict] | None = None) -> list[dict]:
    """Split a line into text nodes with marks (bold, italic, strike, code, link)."""
    marks = marks or []
    nodes: list[dict] = []
    pos = 0
    for m in _INLINE.finditer(line):
        if m.start() > pos:
            nodes.append(_text(line[pos:m.start()], marks))
        if m.group("code") is not None:
            nodes.append(_text(m.group("code"), marks + [{"type": "code"}]))
        elif m.group("ltext") is not None:
            href = m.group("href")
            if is_safe_href(href):
                nodes.extend(parse_inline(m.group("ltext"), marks + [{"type": "link", "attrs": {"href": href}}]))
            else:
                nodes.append(_text(m.group(0), marks))
        elif m.group("btext") is not None:
            nodes.extend(parse_inline(m.group("btext"), marks + [{"type": "bold"}]))
        elif m.group("stext") is not None:
            nodes.extend(parse_inline(m.group("stext"), marks + [{"type": "strike"}]))
        else:
            nodes.extend(parse_inline(m.group("itext"), marks + [{"type": "italic"}]))
        pos = m.end()
    if pos < len(line):
        nodes.append(_text(line[pos:], marks))
    out = [n for n in nodes if n["text"]]
    for n in out:
        if not n.get("marks"):
            n.pop("marks", None)
    return out


def _paragraph(line: str, markdown: bool = True) -> dict:
    content = parse_inline(line) if markdown else ([_text(line)] if line else [])
    node: dict = {"type": "paragraph"}
    if content:
        node["content"] = content
    return node


# ------------------------------------------------------------------ plain text

def text_to_doc(text: str) -> dict:
    """Plain text: one paragraph per line, blank lines kept as empty paragraphs."""
    lines = text.split("\n")
    while lines and not lines[-1].strip():
        lines.pop()
    return {"type": "doc", "content": [_paragraph(line, markdown=False) for line in lines]}


# -------------------------------------------------------------------- markdown

_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_LIST = re.compile(r"^(?P<indent>[ \t]*)(?:(?P<bullet>[-*+])|(?P<num>\d+)[.)])\s+(?P<text>.*)$")
_FENCE = re.compile(r"^\s*(```|~~~)\s*(?P<lang>[\w+-]*)\s*$")
_QUOTE = re.compile(r"^\s*>\s?(.*)$")
_RULE = re.compile(r"^\s*([-*_])(\s*\1){2,}\s*$")


def _indent_width(s: str) -> int:
    return len(s.replace("\t", "    "))


def _lists_to_blocks(items: list[tuple[int, str, int | None, str]]) -> list[dict]:
    """Split a run of list lines into top-level lists (bullet/ordered switches start a new list)."""
    blocks: list[dict] = []
    run: list[tuple[int, str, int | None, str]] = []
    base = min(i[0] for i in items)
    for it in items:
        if it[0] <= base and run and run[0][1] != it[1]:
            blocks.append(_nest(run))
            run = []
        run.append(it)
    if run:
        blocks.append(_nest(run))
    return blocks


def _nest(items: list[tuple[int, str, int | None, str]]) -> dict:
    base_indent, kind, start, _ = items[0]
    top: dict = {"type": kind, "content": []}
    if kind == "orderedList" and start not in (None, 1):
        top["attrs"] = {"start": start}
    stack: list[tuple[int, dict]] = [(base_indent, top)]
    for indent, k, st, text in items:
        item = {"type": "listItem", "content": [_paragraph(text)]}
        while len(stack) > 1 and indent < stack[-1][0]:
            stack.pop()
        level_indent, current = stack[-1]
        if indent > level_indent and current["content"]:
            child: dict = {"type": k, "content": [item]}
            if k == "orderedList" and st not in (None, 1):
                child["attrs"] = {"start": st}
            current["content"][-1]["content"].append(child)
            stack.append((indent, child))
        else:
            current["content"].append(item)
    return top


def markdown_to_doc(text: str) -> dict:
    blocks: list[dict] = []
    lines = text.split("\n")
    i = 0
    paragraph: list[str] = []

    def flush_paragraph() -> None:
        if paragraph:
            blocks.append(_paragraph(" ".join(s.strip() for s in paragraph)))
            paragraph.clear()

    while i < len(lines):
        line = lines[i].rstrip()
        if not line.strip():
            flush_paragraph()
            i += 1
            continue
        if fence := _FENCE.match(line):
            flush_paragraph()
            marker = fence.group(1)
            code: list[str] = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith(marker):
                code.append(lines[i])
                i += 1
            i += 1  # skip closing fence (or EOF)
            node: dict = {"type": "codeBlock"}
            if fence.group("lang"):
                node["attrs"] = {"language": fence.group("lang")}
            if "\n".join(code):
                node["content"] = [_text("\n".join(code))]
            blocks.append(node)
            continue
        if m := _HEADING.match(line):
            flush_paragraph()
            heading: dict = {"type": "heading", "attrs": {"level": len(m.group(1))}}
            if inline := parse_inline(m.group(2)):
                heading["content"] = inline
            blocks.append(heading)
            i += 1
            continue
        if _RULE.match(line):
            flush_paragraph()
            blocks.append({"type": "horizontalRule"})
            i += 1
            continue
        if _QUOTE.match(line):
            flush_paragraph()
            quoted: list[str] = []
            while i < len(lines) and (q := _QUOTE.match(lines[i])):
                quoted.append(q.group(1))
                i += 1
            inner = markdown_to_doc("\n".join(quoted))["content"]
            blocks.append({"type": "blockquote", "content": inner})
            continue
        if _LIST.match(line):
            flush_paragraph()
            items: list[tuple[int, str, int | None, str]] = []
            while i < len(lines) and (lm := _LIST.match(lines[i].rstrip())):
                kind = "bulletList" if lm.group("bullet") else "orderedList"
                start = int(lm.group("num")) if lm.group("num") else None
                items.append((_indent_width(lm.group("indent")), kind, start, lm.group("text").strip()))
                i += 1
            blocks.extend(_lists_to_blocks(items))
            continue
        paragraph.append(line)
        i += 1
    flush_paragraph()
    return {"type": "doc", "content": blocks or [{"type": "paragraph"}]}


# ------------------------------------------------------------------------ docx

class _HtmlToDoc(HTMLParser):
    """Allow-list converter for the simple HTML mammoth produces."""

    BLOCKS = {"p": "paragraph", "h1": 1, "h2": 2, "h3": 3, "h4": 4, "h5": 5, "h6": 6}
    MARK_TAGS = {"strong": "bold", "b": "bold", "em": "italic", "i": "italic", "u": "underline",
                 "s": "strike", "del": "strike", "code": "code"}
    SKIP = {"script", "style", "head", "title"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root: dict = {"type": "doc", "content": []}
        self.stack: list[dict] = [self.root]   # container nodes
        self.marks: list[dict] = []
        self.skip_depth = 0
        self.block: dict | None = None          # current textblock

    # helpers
    def _container(self) -> dict:
        return self.stack[-1]

    def _ensure_block(self) -> dict:
        if self.block is None:
            container = self._container()
            if container["type"] in ("bulletList", "orderedList"):
                item = {"type": "listItem", "content": []}
                container["content"].append(item)
                self.stack.append(item)
                container = item
            self.block = {"type": "paragraph", "content": []}
            container.setdefault("content", []).append(self.block)
        return self.block

    def _close_block(self) -> None:
        if self.block is not None and not self.block.get("content"):
            self.block.pop("content", None)
        self.block = None

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip_depth += 1
            return
        if self.skip_depth:
            return
        if tag in self.BLOCKS:
            self._close_block()
            level = self.BLOCKS[tag]
            node = {"type": "paragraph", "content": []} if level == "paragraph" else \
                {"type": "heading", "attrs": {"level": level}, "content": []}
            self._container().setdefault("content", []).append(node)
            self.block = node
        elif tag in ("ul", "ol"):
            self._close_block()
            lst = {"type": "bulletList" if tag == "ul" else "orderedList", "content": []}
            parent = self._container()
            parent.setdefault("content", []).append(lst)
            self.stack.append(lst)
        elif tag == "li":
            self._close_block()
            while self._container()["type"] == "listItem":
                self.stack.pop()
            item = {"type": "listItem", "content": []}
            self._container().setdefault("content", []).append(item)
            self.stack.append(item)
        elif tag == "blockquote":
            self._close_block()
            quote = {"type": "blockquote", "content": []}
            self._container().setdefault("content", []).append(quote)
            self.stack.append(quote)
        elif tag == "br":
            self._ensure_block()["content"].append({"type": "hardBreak"})
        elif tag in ("td", "th"):
            self._close_block()  # table cells become their own paragraphs
        elif tag in self.MARK_TAGS:
            self.marks.append({"type": self.MARK_TAGS[tag]})
        elif tag == "a":
            href = dict(attrs).get("href")
            self.marks.append({"type": "link", "attrs": {"href": href}} if is_safe_href(href) else {"type": "_none"})

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self.skip_depth = max(0, self.skip_depth - 1)
            return
        if self.skip_depth:
            return
        if tag in self.BLOCKS or tag in ("td", "th"):
            self._close_block()
        elif tag == "li":
            self._close_block()
            if self._container()["type"] == "listItem":
                self.stack.pop()
        elif tag in ("ul", "ol", "blockquote"):
            self._close_block()
            while len(self.stack) > 1 and self.stack[-1]["type"] == "listItem":
                self.stack.pop()
            if len(self.stack) > 1:
                self.stack.pop()
        elif tag in self.MARK_TAGS or tag == "a":
            if self.marks:
                self.marks.pop()

    def handle_data(self, data):
        if self.skip_depth or not data:
            return
        if self.block is None and not data.strip():
            return
        marks = [m for m in self.marks if m["type"] != "_none"]
        # de-duplicate marks (e.g. <b><strong>)
        seen, uniq = set(), []
        for m in marks:
            key = m["type"]
            if key not in seen:
                seen.add(key)
                uniq.append(m)
        node = _text(" ".join(data.split("\n")), uniq)
        self._ensure_block()["content"].append(node)

    def result(self) -> dict:
        self._close_block()

        def clean(node: dict) -> dict | None:
            if "content" in node:
                kids = [c for c in (clean(k) for k in node["content"]) if c is not None]
                if node["type"] in ("listItem", "blockquote") and not kids:
                    kids = [{"type": "paragraph"}]
                if node["type"] in ("bulletList", "orderedList") and not kids:
                    return None
                if kids:
                    node["content"] = kids
                else:
                    node.pop("content", None)
            if node["type"] == "listItem" and node["content"][0]["type"] != "paragraph":
                node["content"].insert(0, {"type": "paragraph"})
            return node

        doc = clean(self.root) or {"type": "doc"}
        if not doc.get("content"):
            doc["content"] = [{"type": "paragraph"}]
        return doc


def html_to_doc(html: str) -> dict:
    parser = _HtmlToDoc()
    parser.feed(html)
    parser.close()
    return parser.result()


def docx_to_doc(data: bytes) -> dict:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            infos = zf.infolist()
            if len(infos) > DOCX_MAX_ENTRIES or sum(i.file_size for i in infos) > DOCX_MAX_UNZIPPED:
                raise Unprocessable("This .docx file is too large when unpacked.")
            if "word/document.xml" not in zf.namelist():
                raise Unprocessable("This isn't a valid Word (.docx) document.")
    except zipfile.BadZipFile:
        raise Unprocessable("This isn't a valid Word (.docx) document.")
    import mammoth  # imported lazily: only needed for .docx

    def _skip_image(_image):
        return {}  # images are not supported; drop them

    result = mammoth.convert_to_html(
        io.BytesIO(data), convert_image=mammoth.images.img_element(_skip_image)
    )
    doc = html_to_doc(result.value)
    if not any(_has_text(n) for n in doc["content"]):
        raise Unprocessable("This document has no text to import.")
    return doc


def _has_text(node: dict) -> bool:
    if node.get("type") == "text":
        return bool(node.get("text", "").strip())
    return any(_has_text(c) for c in node.get("content", []))


# ------------------------------------------------------------------- dispatch

def convert(filename: str, data: bytes | str) -> dict:
    """Convert an already size/extension-checked upload to a validated Tiptap doc."""
    ext = _ext(filename)
    if ext in DOCX_EXTENSIONS:
        doc = docx_to_doc(data if isinstance(data, bytes) else data.encode())
    else:
        text = data if isinstance(data, str) else decode_text(data)
        doc = markdown_to_doc(text) if ext in (".md", ".markdown") else text_to_doc(text)
    return validate_document(doc)
