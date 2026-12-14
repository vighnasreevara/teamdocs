import { useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { ChevronRight, Info } from "lucide-react";
import { api } from "../lib/api";
import { setSessionUser } from "../lib/session";
import type { User } from "../lib/types";
import { Avatar, Button, Logo, Spinner } from "../components/ui";

const HINTS: Record<string, string> = {
  "alice@teamdocs.dev": "Creates and shares documents",
  "bob@teamdocs.dev": "Receives shared documents",
  "charlie@teamdocs.dev": "Has no access — try opening Alice's links",
};

export function LoginPage() {
  const [users, setUsers] = useState<User[] | null>(null);
  const [waking, setWaking] = useState(0);
  const [failed, setFailed] = useState(false);
  const navigate = useNavigate();
  const location = useLocation();
  const next = (location.state as { from?: string } | null)?.from ?? "/";

  const load = () => {
    setFailed(false);
    api
      .users((n) => setWaking(n))
      .then(setUsers)
      .catch(() => setFailed(true));
  };
  useEffect(load, []);

  function choose(user: User) {
    setSessionUser(user);
    navigate(next, { replace: true });
  }

  return (
    <main className="flex min-h-full items-center justify-center bg-canvas p-4">
      <div className="w-full max-w-[448px] rounded-[28px] bg-white px-8 py-10 shadow-sm ring-1 ring-black/5 sm:px-10">
        <Logo />
        <h1 className="mt-6 text-[28px] leading-9 text-ink">Choose an account</h1>
        <p className="mt-1 text-[15px] text-ink-soft">to continue to TeamDocs</p>

        <div className="mt-6">
          {failed ? (
            <div role="alert" className="rounded-xl bg-[#fce8e6] p-4 text-sm text-[#8c1d18]">
              Can't reach the server.{" "}
              <Button variant="ghost" className="ml-1 h-7 px-3" onClick={load}>
                Try again
              </Button>
            </div>
          ) : users === null ? (
            <div className="flex flex-col items-start gap-2 py-4">
              <Spinner label="Loading accounts" />
              {waking > 0 && (
                <p className="text-sm text-ink-muted">Waking up the server — this can take up to a minute on free hosting…</p>
              )}
            </div>
          ) : (
            <ul className="divide-y divide-line border-y border-line">
              {users.map((u) => (
                <li key={u.id}>
                  <button
                    type="button"
                    onClick={() => choose(u)}
                    className="flex w-full items-center gap-3 px-1 py-3 text-left transition-colors hover:bg-brand-50/60"
                  >
                    <Avatar user={u} size={36} />
                    <span className="min-w-0 flex-1">
                      <span className="block text-sm font-medium text-ink">{u.name}</span>
                      <span className="block truncate text-xs text-ink-muted">
                        {u.email} · {HINTS[u.email] ?? "Demo user"}
                      </span>
                    </span>
                    <ChevronRight size={18} className="text-ink-muted" />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>

        <p className="mt-6 flex gap-2 rounded-xl bg-[#fef7e0] p-3 text-xs leading-5 text-[#5c4300]">
          <Info size={16} className="mt-0.5 shrink-0" />
          Demo sign-in: accounts are seeded and need no password. This is for evaluation only and is not secure
          authentication.
        </p>
      </div>
    </main>
  );
}
