import { AlertTriangle, CloudOff, CloudUpload, Check } from "lucide-react";
import type { SaveStatus } from "../lib/autosave";

const COPY: Record<SaveStatus, string> = {
  saved: "All changes saved",
  unsaved: "Unsaved changes",
  saving: "Saving…",
  error: "Couldn't save — retrying",
  conflict: "Newer version available",
};

export function SaveIndicator({ status, readOnly = false }: { status: SaveStatus; readOnly?: boolean }) {
  if (readOnly) {
    return <span className="text-xs text-ink-muted">View only</span>;
  }
  const icon =
    status === "saved" ? (
      <Check size={14} />
    ) : status === "saving" || status === "unsaved" ? (
      <CloudUpload size={14} />
    ) : status === "error" ? (
      <CloudOff size={14} />
    ) : (
      <AlertTriangle size={14} />
    );
  const tone = status === "error" || status === "conflict" ? "text-[#b3261e]" : "text-ink-muted";
  return (
    <span role="status" aria-live="polite" data-status={status} className={`inline-flex items-center gap-1 text-xs ${tone}`}>
      {icon}
      {COPY[status]}
    </span>
  );
}
