/** Small shared UI primitives: logo, avatar, buttons, spinner, modal, menu. */
import { useEffect, useRef, type ButtonHTMLAttributes, type ReactNode } from "react";
import { X } from "lucide-react";
import { initials } from "../lib/format";
import type { User } from "../lib/types";

export function DocIcon({ size = 24 }: { size?: number }) {
  return (
    <svg width={size * 0.75} height={size} viewBox="0 0 24 32" aria-hidden="true">
      <path d="M2 0h14l8 8v22a2 2 0 0 1-2 2H2a2 2 0 0 1-2-2V2a2 2 0 0 1 2-2z" fill="#1a73e8" />
      <path d="M16 0l8 8h-6a2 2 0 0 1-2-2z" fill="#a8c7fa" />
      <rect x="5" y="14" width="14" height="2" rx="1" fill="#fff" />
      <rect x="5" y="19" width="14" height="2" rx="1" fill="#fff" />
      <rect x="5" y="24" width="9" height="2" rx="1" fill="#fff" />
    </svg>
  );
}

export function Logo() {
  return (
    <span className="flex items-center gap-2.5">
      <DocIcon size={30} />
      <span className="text-[22px] font-normal tracking-tight text-ink-soft">TeamDocs</span>
    </span>
  );
}

export function Avatar({ user, size = 32, ring = false }: { user: Pick<User, "name" | "color">; size?: number; ring?: boolean }) {
  return (
    <span
      className={`inline-flex shrink-0 select-none items-center justify-center rounded-full font-medium text-white ${ring ? "ring-2 ring-white" : ""}`}
      style={{ width: size, height: size, background: user.color, fontSize: size * 0.4 }}
      aria-hidden="true"
      title={user.name}
    >
      {initials(user.name)}
    </span>
  );
}

type Variant = "primary" | "secondary" | "ghost" | "danger";
const variants: Record<Variant, string> = {
  primary: "bg-brand-500 text-white hover:bg-brand-600 hover:shadow-sm disabled:bg-brand-500/60",
  secondary: "border border-line bg-white text-brand-500 hover:bg-brand-50",
  ghost: "text-ink-soft hover:bg-black/5",
  danger: "bg-[#d93025] text-white hover:bg-[#b3261e]",
};

export function Button({
  variant = "secondary",
  className = "",
  children,
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant }) {
  return (
    <button
      type="button"
      className={`inline-flex h-9 items-center justify-center gap-2 rounded-full px-5 text-sm font-medium transition-colors disabled:cursor-not-allowed ${variants[variant]} ${className}`}
      {...rest}
    >
      {children}
    </button>
  );
}

export function IconButton({
  label,
  children,
  className = "",
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & { label: string }) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      className={`inline-flex h-9 w-9 items-center justify-center rounded-full text-ink-soft transition-colors hover:bg-black/5 disabled:opacity-40 ${className}`}
      {...rest}
    >
      {children}
    </button>
  );
}

export function Spinner({ label = "Loading" }: { label?: string }) {
  return (
    <span role="status" className="inline-flex items-center gap-2 text-sm text-ink-muted">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-brand-100 border-t-brand-500" />
      <span className="sr-only">{label}</span>
    </span>
  );
}

export function Modal({
  title,
  onClose,
  children,
  footer,
  width = 520,
}: {
  title: string;
  onClose: () => void;
  children: ReactNode;
  footer?: ReactNode;
  width?: number;
}) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null;
    const first = ref.current?.querySelector<HTMLElement>("input, select, button:not([data-close])");
    first?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
      if (e.key === "Tab" && ref.current) {
        const items = ref.current.querySelectorAll<HTMLElement>(
          "button:not([disabled]), input:not([disabled]), select:not([disabled]), a[href]",
        );
        if (!items.length) return;
        const firstEl = items[0]!;
        const lastEl = items[items.length - 1]!;
        if (e.shiftKey && document.activeElement === firstEl) {
          e.preventDefault();
          lastEl.focus();
        } else if (!e.shiftKey && document.activeElement === lastEl) {
          e.preventDefault();
          firstEl.focus();
        }
      }
    };
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("keydown", onKey);
      previous?.focus?.();
    };
  }, [onClose]);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4" onMouseDown={onClose}>
      <div
        ref={ref}
        role="dialog"
        aria-modal="true"
        aria-labelledby="modal-title"
        className="max-h-[90vh] w-full overflow-auto rounded-3xl bg-white p-6 shadow-2xl"
        style={{ maxWidth: width }}
        onMouseDown={(e) => e.stopPropagation()}
      >
        <div className="mb-4 flex items-start justify-between gap-4">
          <h2 id="modal-title" className="text-[22px] leading-7 text-ink">
            {title}
          </h2>
          <IconButton label="Close" data-close onClick={onClose} className="-mr-2 -mt-1">
            <X size={20} />
          </IconButton>
        </div>
        {children}
        {footer && <div className="mt-6 flex justify-end gap-2">{footer}</div>}
      </div>
    </div>
  );
}
