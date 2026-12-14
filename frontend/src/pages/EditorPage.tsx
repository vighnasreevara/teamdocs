import { useCallback, useEffect, useRef, useState, type KeyboardEvent } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { EditorContent, useEditor } from "@tiptap/react";
import StarterKit from "@tiptap/starter-kit";
import TextAlign from "@tiptap/extension-text-align";
import { CharacterCount, Placeholder } from "@tiptap/extensions";
import { Download, Lock, Eye, RefreshCw, Users } from "lucide-react";
import { api, ApiError } from "../lib/api";
import { AutosaveController, type SaveStatus } from "../lib/autosave";
import { safeFilename, toMarkdown } from "../lib/markdown";
import { firstName, relativeTime } from "../lib/format";
import type { DocumentFull, TiptapDoc, User } from "../lib/types";
import { SaveIndicator } from "../components/SaveIndicator";
import { ShareDialog } from "../components/ShareDialog";
import { Toolbar } from "../components/Toolbar";
import { useToast } from "../components/Toast";
import { UserMenu } from "../components/UserMenu";
import { Avatar, Button, DocIcon, IconButton, Spinner } from "../components/ui";

export function EditorPage({ user }: { user: User }) {
  const { id = "" } = useParams();
  const [doc, setDoc] = useState<DocumentFull | null>(null);
  const [loadError, setLoadError] = useState<{ status: number; message: string } | null>(null);

  const load = useCallback(async () => {
    setLoadError(null);
    setDoc(null);
    try {
      setDoc(await api.getDocument(id));
    } catch (e) {
      const err = e as ApiError;
      setLoadError({ status: err.status ?? 0, message: err.message });
    }
  }, [id]);

  useEffect(() => {
    void load();
  }, [load]);

  if (loadError) return <LoadErrorView error={loadError} user={user} onRetry={load} />;
  if (!doc)
    return (
      <div className="flex h-full items-center justify-center">
        <Spinner label="Opening document" />
      </div>
    );
  // key forces a fresh editor + autosave controller when the document is reloaded
  return <DocumentEditor key={`${doc.id}:${doc.version}`} initial={doc} user={user} onReload={load} />;
}

function DocumentEditor({ initial, user, onReload }: { initial: DocumentFull; user: User; onReload: () => void }) {
  const toast = useToast();
  const location = useLocation();
  const [meta, setMeta] = useState(initial);
  const [title, setTitle] = useState(initial.title);
  const [status, setStatus] = useState<SaveStatus>("saved");
  const [conflict, setConflict] = useState<string | null>(null);
  const [sharing, setSharing] = useState(false);
  const readOnly = initial.role === "viewer";
  const isOwner = initial.role === "owner";
  const titleRef = useRef<HTMLInputElement>(null);

  const saver = useRef<AutosaveController<TiptapDoc> | null>(null);
  if (saver.current === null) {
    saver.current = new AutosaveController<TiptapDoc>({
      initialVersion: initial.version,
      save: async (content, version) => {
        const res = await api.saveContent(initial.id, content, version);
        setMeta((m) => ({ ...m, updated_at: res.updated_at, updated_by: res.updated_by, version: res.version }));
        return { version: res.version };
      },
      isConflict: (err) => err instanceof ApiError && err.status === 409,
      onStatus: (s, detail) => {
        setStatus(s);
        if (s === "conflict") setConflict(detail ?? "Someone else saved a newer version.");
      },
    });
  }

  const editor = useEditor({
    extensions: [
      StarterKit.configure({ link: { openOnClick: false, autolink: true } }),
      TextAlign.configure({ types: ["heading", "paragraph"] }),
      Placeholder.configure({ placeholder: readOnly ? "" : "Start typing…" }),
      CharacterCount,
    ],
    content: initial.content,
    editable: !readOnly,
    immediatelyRender: true,
    editorProps: {
      attributes: {
        "aria-label": `Document body: ${initial.title}`,
        "aria-multiline": "true",
        role: "textbox",
        spellcheck: "true",
      },
    },
    onUpdate: ({ editor: e }) => saver.current?.change(e.getJSON() as TiptapDoc),
  });

  useEffect(() => {
    document.title = `${title || "Untitled document"} - TeamDocs`;
  }, [title]);

  // New blank document: put the cursor in the title so it can be named right away.
  useEffect(() => {
    if ((location.state as { fresh?: boolean } | null)?.fresh) titleRef.current?.select();
    else editor?.commands.focus("start");
  }, [editor, location.state]);

  // Ctrl/Cmd+S saves now; warn before closing with unsaved edits; flush when leaving.
  useEffect(() => {
    const s = saver.current!;
    const onKey = (e: globalThis.KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s") {
        e.preventDefault();
        void s.flush();
      }
    };
    const onBeforeUnload = (e: BeforeUnloadEvent) => {
      if (s.dirty) {
        void s.flush();
        e.preventDefault();
      }
    };
    window.addEventListener("keydown", onKey);
    window.addEventListener("beforeunload", onBeforeUnload);
    return () => {
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("beforeunload", onBeforeUnload);
      // Flush, don't dispose: StrictMode re-runs effects, and a disposed
      // controller would silently stop autosaving.
      void s.flush();
    };
  }, []);

  async function commitTitle() {
    const next = title.replace(/\s+/g, " ").trim();
    if (!next) {
      setTitle(meta.title);
      return;
    }
    if (next === meta.title) return;
    try {
      const res = await api.rename(meta.id, next);
      setMeta((m) => ({ ...m, title: res.title, updated_at: res.updated_at }));
      setTitle(res.title);
    } catch (e) {
      toast.error(e, "Couldn't rename the document.");
      setTitle(meta.title);
    }
  }

  function onTitleKey(e: KeyboardEvent<HTMLInputElement>) {
    if (e.key === "Enter") {
      e.preventDefault();
      editor?.commands.focus("start");
    }
    if (e.key === "Escape") {
      setTitle(meta.title);
      e.currentTarget.blur();
    }
  }

  function downloadMarkdown() {
    if (!editor) return;
    const blob = new Blob([toMarkdown(editor.getJSON() as TiptapDoc)], { type: "text/markdown;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `${safeFilename(meta.title)}.md`;
    a.click();
    URL.revokeObjectURL(a.href);
  }

  const words = editor?.storage.characterCount?.words?.() ?? 0;
  const editedBy = meta.updated_by && meta.updated_by.id !== user.id ? ` by ${firstName(meta.updated_by.name)}` : "";

  return (
    <div className="flex h-full flex-col bg-canvas">
      <header className="bg-white px-3 pt-2 sm:px-4">
        <div className="flex items-center gap-2">
          <Link to="/" aria-label="Back to all documents" className="rounded-lg p-1.5 hover:bg-black/5">
            <DocIcon size={34} />
          </Link>
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-2">
              <label htmlFor="doc-title" className="sr-only">
                Document title
              </label>
              <input
                id="doc-title"
                ref={titleRef}
                value={title}
                readOnly={readOnly}
                maxLength={200}
                onChange={(e) => setTitle(e.target.value)}
                onBlur={commitTitle}
                onKeyDown={onTitleKey}
                style={{ width: `${Math.min(Math.max(title.length, 8) + 2, 60)}ch` }}
                className="h-7 max-w-full truncate rounded border border-transparent px-1.5 text-lg text-ink hover:border-line focus:border-brand-500 focus:outline-none read-only:hover:border-transparent"
              />
              {!isOwner && (
                <span className="hidden shrink-0 items-center gap-1 rounded-full bg-black/5 px-2 py-0.5 text-xs text-ink-soft sm:inline-flex">
                  {readOnly ? <Eye size={12} /> : null}
                  {readOnly ? "Viewer" : "Editor"} · owned by {firstName(meta.owner.name)}
                </span>
              )}
            </div>
            <div className="flex items-center gap-3 px-1.5 pb-1">
              <SaveIndicator status={status} readOnly={readOnly} />
              <span className="hidden text-xs text-ink-muted md:inline" title={new Date(meta.updated_at).toLocaleString()}>
                Last edit {relativeTime(meta.updated_at)}
                {editedBy}
              </span>
            </div>
          </div>
          <IconButton label="Download as Markdown (.md)" onClick={downloadMarkdown}>
            <Download size={20} />
          </IconButton>
          {isOwner ? (
            <Button variant="primary" onClick={() => setSharing(true)} className="h-10 px-5">
              <Lock size={16} /> Share
            </Button>
          ) : (
            <IconButton label="See who has access" onClick={() => setSharing(true)}>
              <Users size={20} />
            </IconButton>
          )}
          <UserMenu user={user} />
        </div>
        <div className="py-2">{editor && <Toolbar editor={editor} readOnly={readOnly} />}</div>
      </header>

      {conflict && (
        <div role="alert" className="flex flex-wrap items-center justify-center gap-3 bg-[#fef7e0] px-4 py-2 text-sm text-[#5c4300]">
          <span>{conflict} Your latest edits were not saved.</span>
          <Button variant="secondary" className="h-8" onClick={onReload}>
            <RefreshCw size={14} /> Load latest version
          </Button>
        </div>
      )}
      {readOnly && (
        <div className="bg-[#e8f0fe] px-4 py-1.5 text-center text-sm text-brand-700">
          You have view-only access. Ask {meta.owner.name} for edit access.
        </div>
      )}

      <main className="flex-1 overflow-auto px-2 py-4 sm:px-6 sm:py-6" onMouseDown={(e) => {
        // Clicking the grey canvas below the text focuses the editor, like Docs.
        if (e.target === e.currentTarget) {
          e.preventDefault();
          editor?.commands.focus("end");
        }
      }}>
        <div className="doc-page mx-auto w-full max-w-[816px] bg-white px-6 py-10 shadow-page sm:px-[72px] sm:py-[72px] lg:px-[96px]">
          <EditorContent editor={editor} />
        </div>
        <div className="mx-auto mt-3 flex max-w-[816px] items-center justify-between px-1 text-xs text-ink-muted">
          <span>
            {words.toLocaleString()} {words === 1 ? "word" : "words"}
          </span>
          <span className="flex items-center gap-1.5">
            <Avatar user={meta.owner} size={18} /> Owner: {meta.owner.name}
            {meta.shared_with_count > 0 && ` · shared with ${meta.shared_with_count}`}
          </span>
        </div>
      </main>

      {sharing && (
        <ShareDialog
          docId={meta.id}
          title={meta.title}
          me={user}
          isOwner={isOwner}
          onClose={() => setSharing(false)}
          onChanged={() =>
            api.getDocument(meta.id).then((d) => setMeta((m) => ({ ...m, shared_with_count: d.shared_with_count }))).catch(() => undefined)
          }
        />
      )}
    </div>
  );
}

function LoadErrorView({
  error,
  user,
  onRetry,
}: {
  error: { status: number; message: string };
  user: User;
  onRetry: () => void;
}) {
  const navigate = useNavigate();
  const noAccess = error.status === 404 || error.status === 403;
  return (
    <div className="flex h-full flex-col">
      <header className="flex h-16 items-center justify-between border-b border-line/60 px-4">
        <Link to="/" aria-label="Back to all documents" className="rounded-lg p-1.5 hover:bg-black/5">
          <DocIcon size={30} />
        </Link>
        <UserMenu user={user} />
      </header>
      <main className="flex flex-1 flex-col items-center justify-center p-6 text-center">
        <div className="mb-5 flex h-20 w-20 items-center justify-center rounded-full bg-[#f1f3f4]">
          <Lock size={34} className="text-ink-muted" />
        </div>
        <h1 className="text-2xl text-ink">{noAccess ? "You need access" : "Couldn't open this document"}</h1>
        <p className="mt-2 max-w-md text-sm text-ink-soft">
          {noAccess
            ? `This document doesn't exist, or it hasn't been shared with ${user.email}. Ask the owner to share it with you.`
            : error.message}
        </p>
        <div className="mt-6 flex gap-2">
          {!noAccess && (
            <Button onClick={onRetry}>
              <RefreshCw size={16} /> Try again
            </Button>
          )}
          <Button variant="primary" onClick={() => navigate("/")}>
            Go to my documents
          </Button>
        </div>
      </main>
    </div>
  );
}
