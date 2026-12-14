import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link2 } from "lucide-react";
import { api, ApiError } from "../lib/api";
import type { Role, Share, User } from "../lib/types";
import { Avatar, Button, Modal, Spinner } from "./ui";
import { useToast } from "./Toast";

type GrantRole = Exclude<Role, "owner">;

export function ShareDialog({
  docId,
  title,
  me,
  isOwner,
  onClose,
  onChanged,
}: {
  docId: string;
  title: string;
  me: User;
  isOwner: boolean;
  onClose: () => void;
  onChanged?: () => void;
}) {
  const toast = useToast();
  const [shares, setShares] = useState<Share[] | null>(null);
  const [people, setPeople] = useState<User[]>([]);
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<GrantRole>("editor");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setShares(await api.listShares(docId));
    } catch (e) {
      toast.error(e, "Couldn't load who has access.");
    }
  }, [docId, toast]);

  useEffect(() => {
    void load();
    if (isOwner) api.users().then(setPeople).catch(() => undefined);
  }, [load, isOwner]);

  const suggestions = people.filter((p) => p.id !== me.id && !shares?.some((s) => s.user.id === p.id));

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    const value = email.trim();
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value)) {
      setError("Enter a valid email address.");
      return;
    }
    setBusy(true);
    try {
      const res = await api.share(docId, value, role);
      toast.show(
        res.created ? `Shared with ${res.user.name} as ${res.role}` : `${res.user.name} already has access (${res.role})`,
        "success",
      );
      setEmail("");
      await load();
      onChanged?.();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Couldn't share. Try again.");
    } finally {
      setBusy(false);
    }
  }

  async function changeRole(userId: string, next: GrantRole | "remove") {
    try {
      if (next === "remove") await api.revoke(docId, userId);
      else await api.changeRole(docId, userId, next);
      await load();
      onChanged?.();
    } catch (err) {
      toast.error(err);
    }
  }

  async function copyLink() {
    try {
      await navigator.clipboard.writeText(`${location.origin}/docs/${docId}`);
      toast.show("Link copied. Only people with access can open it.", "success");
    } catch {
      toast.show("Couldn't copy the link.", "error");
    }
  }

  return (
    <Modal
      title={`Share “${title}”`}
      onClose={onClose}
      footer={
        <>
          <Button onClick={copyLink}>
            <Link2 size={18} /> Copy link
          </Button>
          <Button variant="primary" onClick={onClose}>
            Done
          </Button>
        </>
      }
    >
      {isOwner ? (
        <form onSubmit={submit} className="mb-5" noValidate>
          <div className="flex gap-2">
            <label htmlFor="share-email" className="sr-only">
              Email address
            </label>
            <input
              id="share-email"
              type="email"
              autoComplete="off"
              placeholder="Add people by email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              aria-invalid={!!error}
              aria-describedby={error ? "share-error" : "share-hint"}
              className="h-12 min-w-0 flex-1 rounded-lg border border-line px-3 text-[15px] outline-none focus:border-brand-500 focus:ring-1 focus:ring-brand-500"
            />
            <label htmlFor="share-role" className="sr-only">
              Role
            </label>
            <select
              id="share-role"
              value={role}
              onChange={(e) => setRole(e.target.value as GrantRole)}
              className="h-12 rounded-lg border border-line bg-white px-2 text-sm"
            >
              <option value="editor">Editor</option>
              <option value="viewer">Viewer</option>
            </select>
            <Button variant="primary" type="submit" disabled={busy || !email.trim()} className="h-12">
              {busy ? "Sharing…" : "Share"}
            </Button>
          </div>
          {error ? (
            <p id="share-error" role="alert" className="mt-2 text-sm text-[#b3261e]">
              {error}
            </p>
          ) : suggestions.length > 0 ? (
            <div id="share-hint" className="mt-3 flex flex-wrap items-center gap-2">
              <span className="text-xs text-ink-muted">Suggested:</span>
              {suggestions.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => setEmail(p.email)}
                  className="inline-flex items-center gap-1.5 rounded-full border border-line py-0.5 pl-0.5 pr-3 text-xs text-ink-soft hover:bg-brand-50"
                >
                  <Avatar user={p} size={20} /> {p.name}
                </button>
              ))}
            </div>
          ) : (
            <p id="share-hint" className="mt-2 text-xs text-ink-muted">
              Everyone in this demo already has access.
            </p>
          )}
        </form>
      ) : (
        <p className="mb-4 rounded-lg bg-canvas px-3 py-2 text-sm text-ink-muted">
          Only the owner can change who has access.
        </p>
      )}

      <h3 className="mb-2 text-sm font-medium text-ink">People with access</h3>
      {shares === null ? (
        <Spinner />
      ) : (
        <ul className="divide-y divide-transparent">
          {shares.map((s) => (
            <li key={s.user.id} className="flex items-center gap-3 py-2">
              <Avatar user={s.user} size={36} />
              <div className="min-w-0 flex-1">
                <div className="truncate text-sm font-medium">
                  {s.user.name}
                  {s.user.id === me.id && <span className="font-normal text-ink-muted"> (you)</span>}
                </div>
                <div className="truncate text-xs text-ink-muted">{s.user.email}</div>
              </div>
              {s.role === "owner" || !isOwner ? (
                <span className="px-2 text-sm capitalize text-ink-muted">{s.role}</span>
              ) : (
                <>
                  <label htmlFor={`role-${s.user.id}`} className="sr-only">
                    Role for {s.user.name}
                  </label>
                  <select
                    id={`role-${s.user.id}`}
                    value={s.role}
                    onChange={(e) => void changeRole(s.user.id, e.target.value as GrantRole | "remove")}
                    className="rounded-md bg-transparent px-2 py-1 text-sm hover:bg-black/5"
                  >
                    <option value="editor">Editor</option>
                    <option value="viewer">Viewer</option>
                    <option value="remove">Remove access</option>
                  </select>
                </>
              )}
            </li>
          ))}
        </ul>
      )}
    </Modal>
  );
}
