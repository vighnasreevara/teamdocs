import { useCallback, useEffect, useMemo, useRef, useState, type ChangeEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { FileUp, MoreVertical, Pencil, Plus, Search, Trash2, Users, X } from "lucide-react";
import { api } from "../lib/api";
import { ACCEPTED_IMPORT, checkImportFile, relativeTime } from "../lib/format";
import type { DocumentList, DocumentSummary, User } from "../lib/types";
import { useToast } from "../components/Toast";
import { UserMenu } from "../components/UserMenu";
import { Avatar, Button, DocIcon, IconButton, Logo, Modal } from "../components/ui";

type Tab = "owned" | "shared";

export function HomePage({ user }: { user: User }) {
  const [docs, setDocs] = useState<DocumentList | null>(null);
  const [failed, setFailed] = useState(false);
  const [query, setQuery] = useState("");
  const [tab, setTab] = useState<Tab>("owned");
  const [busy, setBusy] = useState<"new" | "import" | null>(null);
  const [toDelete, setToDelete] = useState<DocumentSummary | null>(null);
  const [toRename, setToRename] = useState<DocumentSummary | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const navigate = useNavigate();
  const toast = useToast();

  const load = useCallback(async () => {
    setFailed(false);
    try {
      setDocs(await api.listDocuments());
    } catch (e) {
      setFailed(true);
      toast.error(e, "Couldn't load your documents.");
    }
  }, [toast]);

  useEffect(() => {
    document.title = "TeamDocs";
    void load();
  }, [load]);

  async function createBlank() {
    setBusy("new");
    try {
      const doc = await api.createDocument();
      navigate(`/docs/${doc.id}`, { state: { fresh: true } });
    } catch (e) {
      toast.error(e, "Couldn't create a document.");
      setBusy(null);
    }
  }

  async function onFile(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    const problem = checkImportFile(file);
    if (problem) {
      toast.show(problem, "error");
      return;
    }
    setBusy("import");
    try {
      const doc = await api.importFile(file);
      toast.show(`Imported “${file.name}”`, "success");
      navigate(`/docs/${doc.id}`);
    } catch (err) {
      toast.error(err, "Couldn't import that file.");
      setBusy(null);
    }
  }

  async function confirmDelete() {
    if (!toDelete) return;
    const target = toDelete;
    setToDelete(null);
    try {
      await api.deleteDocument(target.id);
      toast.show(`Deleted “${target.title}”`, "success");
      void load();
    } catch (e) {
      toast.error(e);
    }
  }

  const list = useMemo(() => {
    const items = docs ? docs[tab] : [];
    const q = query.trim().toLowerCase();
    return q ? items.filter((d) => d.title.toLowerCase().includes(q) || d.owner.name.toLowerCase().includes(q)) : items;
  }, [docs, tab, query]);

  return (
    <div className="min-h-full bg-white">
      <header className="sticky top-0 z-30 flex h-16 items-center gap-4 border-b border-line/60 bg-white px-4 sm:px-6">
        <Link to="/" aria-label="TeamDocs home" className="shrink-0">
          <Logo />
        </Link>
        <div className="mx-auto hidden w-full max-w-[720px] sm:block">
          <label className="flex h-12 items-center gap-3 rounded-full bg-[#e9eef6] px-4 focus-within:bg-white focus-within:shadow-md">
            <Search size={20} className="text-ink-soft" />
            <span className="sr-only">Search documents</span>
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search"
              className="h-full flex-1 bg-transparent text-base outline-none"
            />
            {query && (
              <IconButton label="Clear search" onClick={() => setQuery("")} className="h-8 w-8">
                <X size={18} />
              </IconButton>
            )}
          </label>
        </div>
        <div className="ml-auto">
          <UserMenu user={user} />
        </div>
      </header>

      <section aria-labelledby="start-heading" className="bg-[#f1f3f4]">
        <div className="mx-auto max-w-[1000px] px-4 py-6 sm:px-6">
          <h2 id="start-heading" className="mb-3 text-base text-ink">
            Start a new document
          </h2>
          <div className="flex flex-wrap items-start gap-5">
            <StartTile
              label="Blank document"
              busy={busy === "new"}
              disabled={busy !== null}
              onClick={createBlank}
              icon={<Plus size={56} strokeWidth={1.2} className="text-brand-500" />}
            />
            <StartTile
              label="Import a file"
              hint=".txt, .md (1 MB) · .docx (5 MB)"
              busy={busy === "import"}
              disabled={busy !== null}
              onClick={() => fileRef.current?.click()}
              icon={<FileUp size={48} strokeWidth={1.2} className="text-brand-500" />}
            />
            <input ref={fileRef} type="file" accept={ACCEPTED_IMPORT} className="hidden" onChange={onFile} aria-hidden="true" tabIndex={-1} />
          </div>
        </div>
      </section>

      <main className="mx-auto max-w-[1000px] px-4 pb-16 pt-4 sm:px-6">
        <div role="tablist" aria-label="Documents" className="flex gap-1 border-b border-line">
          {(["owned", "shared"] as const).map((t) => (
            <button
              key={t}
              role="tab"
              type="button"
              aria-selected={tab === t}
              onClick={() => setTab(t)}
              className={`-mb-px border-b-[3px] px-4 py-3 text-sm font-medium transition-colors ${
                tab === t ? "border-brand-500 text-brand-500" : "border-transparent text-ink-soft hover:bg-black/[.03]"
              }`}
            >
              {t === "owned" ? "My documents" : "Shared with me"}
              {docs && <span className="ml-2 rounded-full bg-black/5 px-2 py-0.5 text-xs">{docs[t].length}</span>}
            </button>
          ))}
        </div>

        {failed ? (
          <div role="alert" className="mt-10 text-center text-sm text-ink-muted">
            Couldn't load documents.{" "}
            <Button variant="ghost" onClick={load}>
              Retry
            </Button>
          </div>
        ) : docs === null ? (
          <ul aria-busy="true" aria-label="Loading documents" className="mt-2">
            {[0, 1, 2].map((i) => (
              <li key={i} className="flex h-14 animate-pulse items-center gap-4 px-2">
                <span className="h-6 w-5 rounded bg-black/10" />
                <span className="h-3 w-1/3 rounded bg-black/10" />
              </li>
            ))}
          </ul>
        ) : list.length === 0 ? (
          <EmptyState tab={tab} searching={!!query} onCreate={createBlank} />
        ) : (
          <table className="mt-1 w-full table-fixed text-sm">
            <thead>
              <tr className="text-left text-ink-soft">
                <th className="py-3 pl-2 font-medium">Name</th>
                <th className="hidden w-48 font-medium sm:table-cell">{tab === "owned" ? "Shared" : "Owner"}</th>
                <th className="w-36 font-medium">Last modified</th>
                <th className="w-12" />
              </tr>
            </thead>
            <tbody>
              {list.map((d) => (
                <DocRow key={d.id} doc={d} me={user} tab={tab} onDelete={() => setToDelete(d)} onRename={() => setToRename(d)} />
              ))}
            </tbody>
          </table>
        )}
      </main>

      {toRename && (
        <RenameDialog
          doc={toRename}
          onClose={() => setToRename(null)}
          onRenamed={() => {
            setToRename(null);
            void load();
          }}
        />
      )}

      {toDelete && (
        <Modal
          title="Delete document?"
          onClose={() => setToDelete(null)}
          width={440}
          footer={
            <>
              <Button variant="ghost" onClick={() => setToDelete(null)}>
                Cancel
              </Button>
              <Button variant="danger" onClick={confirmDelete}>
                Delete
              </Button>
            </>
          }
        >
          <p className="text-sm text-ink-soft">
            “{toDelete.title}” will be permanently deleted for you and everyone it's shared with.
          </p>
        </Modal>
      )}
    </div>
  );
}

function StartTile({
  label,
  hint,
  icon,
  onClick,
  busy,
  disabled,
}: {
  label: string;
  hint?: string;
  icon: React.ReactNode;
  onClick: () => void;
  busy: boolean;
  disabled: boolean;
}) {
  return (
    <button type="button" onClick={onClick} disabled={disabled} className="group text-left disabled:opacity-60">
      <span className="flex h-[168px] w-[132px] items-center justify-center rounded border border-line bg-white transition-colors group-hover:border-brand-500">
        {busy ? <span className="h-6 w-6 animate-spin rounded-full border-2 border-brand-100 border-t-brand-500" /> : icon}
      </span>
      <span className="mt-2 block text-sm font-medium text-ink">{label}</span>
      {hint && <span className="block text-xs text-ink-muted">{hint}</span>}
    </button>
  );
}

function DocRow({
  doc,
  me,
  tab,
  onDelete,
  onRename,
}: {
  doc: DocumentSummary;
  me: User;
  tab: Tab;
  onDelete: () => void;
  onRename: () => void;
}) {
  const [menu, setMenu] = useState(false);
  const navigate = useNavigate();
  const editedBy = doc.updated_by && doc.updated_by.id !== me.id ? ` by ${doc.updated_by.name.split(" ")[0]}` : "";
  return (
    <tr
      className="cursor-pointer rounded-full border-t border-line/60 hover:bg-[#e8f0fe]/60"
      onClick={() => navigate(`/docs/${doc.id}`)}
    >
      <td className="py-2.5 pl-2">
        <Link
          to={`/docs/${doc.id}`}
          className="flex min-w-0 items-center gap-3 font-medium text-ink outline-none"
          onClick={(e) => e.stopPropagation()}
        >
          <DocIcon size={22} />
          <span className="truncate">{doc.title}</span>
          {doc.role !== "owner" && (
            <span className="shrink-0 rounded-full bg-black/5 px-2 py-0.5 text-[11px] font-normal capitalize text-ink-soft">
              {doc.role}
            </span>
          )}
        </Link>
      </td>
      <td className="hidden text-ink-soft sm:table-cell">
        {tab === "owned" ? (
          doc.shared_with_count > 0 ? (
            <span className="inline-flex items-center gap-1.5">
              <Users size={16} /> {doc.shared_with_count} {doc.shared_with_count === 1 ? "person" : "people"}
            </span>
          ) : (
            <span className="text-ink-muted">Only you</span>
          )
        ) : (
          <span className="inline-flex items-center gap-2">
            <Avatar user={doc.owner} size={22} /> {doc.owner.name}
          </span>
        )}
      </td>
      <td className="text-ink-soft" title={new Date(doc.updated_at).toLocaleString()}>
        {relativeTime(doc.updated_at)}
        <span className="hidden text-ink-muted lg:inline">{editedBy}</span>
      </td>
      <td className="relative pr-2 text-right" onClick={(e) => e.stopPropagation()}>
        {doc.role !== "viewer" && (
          <>
            <IconButton label={`More actions for ${doc.title}`} onClick={() => setMenu((m) => !m)} aria-expanded={menu}>
              <MoreVertical size={18} />
            </IconButton>
            {menu && (
              <div
                role="menu"
                className="absolute right-2 top-11 z-20 w-44 rounded-lg bg-white py-2 text-left shadow-lg ring-1 ring-black/10"
                onMouseLeave={() => setMenu(false)}
              >
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setMenu(false);
                    onRename();
                  }}
                  className="flex w-full items-center gap-3 px-4 py-2 text-sm hover:bg-black/5"
                >
                  <Pencil size={16} /> Rename
                </button>
                {doc.role === "owner" && (
                  <button
                    type="button"
                    role="menuitem"
                    onClick={() => {
                      setMenu(false);
                      onDelete();
                    }}
                    className="flex w-full items-center gap-3 px-4 py-2 text-sm hover:bg-black/5"
                  >
                    <Trash2 size={16} /> Delete
                  </button>
                )}
              </div>
            )}
          </>
        )}
      </td>
    </tr>
  );
}

function EmptyState({ tab, searching, onCreate }: { tab: Tab; searching: boolean; onCreate: () => void }) {
  if (searching) return <p className="py-16 text-center text-sm text-ink-muted">No documents match your search.</p>;
  return (
    <div className="flex flex-col items-center py-16 text-center">
      <div className="mb-4 opacity-80">
        <DocIcon size={48} />
      </div>
      {tab === "owned" ? (
        <>
          <p className="text-base text-ink">No documents yet</p>
          <p className="mt-1 max-w-sm text-sm text-ink-muted">Create a blank document or import a .txt or .md file to get started.</p>
          <Button variant="primary" className="mt-5" onClick={onCreate}>
            <Plus size={18} /> New document
          </Button>
        </>
      ) : (
        <>
          <p className="text-base text-ink">Nothing shared with you yet</p>
          <p className="mt-1 max-w-sm text-sm text-ink-muted">When someone shares a document with you, it appears here.</p>
        </>
      )}
    </div>
  );
}

function RenameDialog({ doc, onClose, onRenamed }: { doc: DocumentSummary; onClose: () => void; onRenamed: () => void }) {
  const [value, setValue] = useState(doc.title);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const toast = useToast();

  async function save() {
    const next = value.replace(/\s+/g, " ").trim();
    if (!next) {
      setError("Title can't be empty.");
      return;
    }
    setBusy(true);
    try {
      await api.rename(doc.id, next);
      toast.show("Renamed", "success");
      onRenamed();
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }

  return (
    <Modal
      title="Rename"
      onClose={onClose}
      width={440}
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>
            Cancel
          </Button>
          <Button variant="primary" onClick={save} disabled={busy}>
            OK
          </Button>
        </>
      }
    >
      <label htmlFor="rename-input" className="sr-only">
        New title
      </label>
      <input
        id="rename-input"
        value={value}
        maxLength={200}
        onChange={(e) => setValue(e.target.value)}
        onKeyDown={(e) => e.key === "Enter" && void save()}
        onFocus={(e) => e.currentTarget.select()}
        aria-invalid={!!error}
        className="h-12 w-full rounded-lg border border-line px-3 text-[15px] outline-none focus:border-brand-500 focus:ring-1 focus:ring-brand-500"
      />
      {error && (
        <p role="alert" className="mt-2 text-sm text-[#b3261e]">
          {error}
        </p>
      )}
    </Modal>
  );
}
