import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { LogOut } from "lucide-react";
import { setSessionUser } from "../lib/session";
import type { User } from "../lib/types";
import { Avatar } from "./ui";

export function UserMenu({ user }: { user: User }) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const navigate = useNavigate();

  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => !ref.current?.contains(e.target as Node) && setOpen(false);
    const esc = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", esc);
    return () => {
      document.removeEventListener("mousedown", close);
      document.removeEventListener("keydown", esc);
    };
  }, [open]);

  return (
    <div className="relative" ref={ref}>
      <button
        type="button"
        aria-label={`Account: ${user.name}`}
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
        className="rounded-full p-1 hover:bg-black/5"
      >
        <Avatar user={user} size={32} />
      </button>
      {open && (
        <div role="menu" className="absolute right-0 top-11 z-40 w-72 rounded-3xl bg-[#e9eef6] p-2 shadow-xl">
          <div className="flex flex-col items-center gap-2 rounded-2xl bg-white px-4 py-5 text-center">
            <Avatar user={user} size={56} />
            <div>
              <div className="font-medium">{user.name}</div>
              <div className="text-sm text-ink-muted">{user.email}</div>
            </div>
            <span className="rounded-full bg-[#fef7e0] px-2.5 py-0.5 text-[11px] font-medium text-[#8a5a00]">
              Demo account
            </span>
          </div>
          <button
            type="button"
            role="menuitem"
            onClick={() => {
              setSessionUser(null);
              navigate("/login");
            }}
            className="mt-2 flex w-full items-center gap-3 rounded-full px-4 py-2.5 text-sm hover:bg-black/5"
          >
            <LogOut size={18} /> Switch account
          </button>
        </div>
      )}
    </div>
  );
}
