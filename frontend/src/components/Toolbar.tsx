import { useEditorState, type Editor } from "@tiptap/react";
import {
  AlignCenter,
  AlignLeft,
  AlignRight,
  Bold,
  Italic,
  List,
  ListOrdered,
  Redo2,
  RemoveFormatting,
  Underline,
  Undo2,
} from "lucide-react";
import type { ReactNode } from "react";

export const STYLE_OPTIONS = [
  { value: "p", label: "Normal text" },
  { value: "h1", label: "Heading 1" },
  { value: "h2", label: "Heading 2" },
  { value: "h3", label: "Heading 3" },
] as const;

function Tool({
  label,
  shortcut,
  active = false,
  disabled = false,
  onClick,
  children,
}: {
  label: string;
  shortcut?: string;
  active?: boolean;
  disabled?: boolean;
  onClick: () => void;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      aria-label={label}
      aria-pressed={active}
      title={shortcut ? `${label} (${shortcut})` : label}
      disabled={disabled}
      onMouseDown={(e) => e.preventDefault()} // keep the editor selection
      onClick={onClick}
      className={`inline-flex h-7 w-7 items-center justify-center rounded transition-colors disabled:opacity-35 ${
        active ? "bg-brand-100 text-brand-700" : "text-ink-soft hover:bg-black/[.07]"
      }`}
    >
      {children}
    </button>
  );
}

const Divider = () => <span className="mx-1 h-5 w-px bg-line" aria-hidden="true" />;

export function Toolbar({ editor, readOnly }: { editor: Editor; readOnly: boolean }) {
  const s = useEditorState({
    editor,
    selector: ({ editor: e }) => ({
      bold: e.isActive("bold"),
      italic: e.isActive("italic"),
      underline: e.isActive("underline"),
      bullet: e.isActive("bulletList"),
      ordered: e.isActive("orderedList"),
      style: e.isActive("heading", { level: 1 })
        ? "h1"
        : e.isActive("heading", { level: 2 })
          ? "h2"
          : e.isActive("heading", { level: 3 })
            ? "h3"
            : "p",
      align: e.isActive({ textAlign: "center" }) ? "center" : e.isActive({ textAlign: "right" }) ? "right" : "left",
      canUndo: e.can().undo(),
      canRedo: e.can().redo(),
    }),
  });

  const chain = () => editor.chain().focus();
  const setStyle = (v: string) => {
    if (v === "p") chain().setParagraph().run();
    else chain().setHeading({ level: Number(v[1]) as 1 | 2 | 3 }).run();
  };
  const off = readOnly;

  return (
    <div
      role="toolbar"
      aria-label="Formatting"
      className="flex flex-wrap items-center gap-0.5 rounded-full bg-toolbar px-3 py-1"
    >
      <Tool label="Undo" shortcut="Ctrl+Z" disabled={off || !s.canUndo} onClick={() => chain().undo().run()}>
        <Undo2 size={17} />
      </Tool>
      <Tool label="Redo" shortcut="Ctrl+Y" disabled={off || !s.canRedo} onClick={() => chain().redo().run()}>
        <Redo2 size={17} />
      </Tool>
      <Divider />
      <label className="sr-only" htmlFor="style-select">
        Text style
      </label>
      <select
        id="style-select"
        value={s.style}
        disabled={off}
        onChange={(e) => setStyle(e.target.value)}
        className="h-7 rounded bg-transparent px-1.5 text-sm text-ink hover:bg-black/[.07] disabled:opacity-35"
      >
        {STYLE_OPTIONS.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
      <Divider />
      <Tool label="Bold" shortcut="Ctrl+B" active={s.bold} disabled={off} onClick={() => chain().toggleBold().run()}>
        <Bold size={17} strokeWidth={2.4} />
      </Tool>
      <Tool label="Italic" shortcut="Ctrl+I" active={s.italic} disabled={off} onClick={() => chain().toggleItalic().run()}>
        <Italic size={17} />
      </Tool>
      <Tool
        label="Underline"
        shortcut="Ctrl+U"
        active={s.underline}
        disabled={off}
        onClick={() => chain().toggleUnderline().run()}
      >
        <Underline size={17} />
      </Tool>
      <Divider />
      <Tool label="Align left" active={s.align === "left"} disabled={off} onClick={() => chain().setTextAlign("left").run()}>
        <AlignLeft size={17} />
      </Tool>
      <Tool label="Align center" active={s.align === "center"} disabled={off} onClick={() => chain().setTextAlign("center").run()}>
        <AlignCenter size={17} />
      </Tool>
      <Tool label="Align right" active={s.align === "right"} disabled={off} onClick={() => chain().setTextAlign("right").run()}>
        <AlignRight size={17} />
      </Tool>
      <Divider />
      <Tool
        label="Bulleted list"
        shortcut="Ctrl+Shift+8"
        active={s.bullet}
        disabled={off}
        onClick={() => chain().toggleBulletList().run()}
      >
        <List size={17} />
      </Tool>
      <Tool
        label="Numbered list"
        shortcut="Ctrl+Shift+7"
        active={s.ordered}
        disabled={off}
        onClick={() => chain().toggleOrderedList().run()}
      >
        <ListOrdered size={17} />
      </Tool>
      <Divider />
      <Tool
        label="Clear formatting"
        shortcut="Ctrl+\\"
        disabled={off}
        onClick={() => chain().unsetAllMarks().clearNodes().run()}
      >
        <RemoveFormatting size={17} />
      </Tool>
    </div>
  );
}
