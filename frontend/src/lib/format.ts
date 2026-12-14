/** Display helpers. */

export function relativeTime(iso: string, now: Date = new Date()): string {
  const then = new Date(iso);
  const sec = Math.round((now.getTime() - then.getTime()) / 1000);
  if (sec < 45) return "just now";
  const min = Math.round(sec / 60);
  if (min < 60) return `${min} min ago`;
  const hr = Math.round(min / 60);
  if (hr < 24 && then.getDate() === now.getDate()) return then.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
  const sameYear = then.getFullYear() === now.getFullYear();
  return then.toLocaleDateString([], { month: "short", day: "numeric", ...(sameYear ? {} : { year: "numeric" }) });
}

export function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0]!.toUpperCase())
    .join("");
}

export function firstName(name: string): string {
  return name.split(/\s+/)[0] ?? name;
}

export const ACCEPTED_IMPORT =
  ".txt,.md,.markdown,.docx,text/plain,text/markdown,application/vnd.openxmlformats-officedocument.wordprocessingml.document";
export const IMPORT_LIMITS: Record<string, number> = { ".txt": 1_000_000, ".md": 1_000_000, ".markdown": 1_000_000, ".docx": 5_000_000 };

/** Client-side pre-check so users get instant feedback; the server re-validates. */
export function checkImportFile(file: File): string | null {
  const ext = file.name.toLowerCase().match(/\.[^.]+$/)?.[0] ?? "";
  const limit = IMPORT_LIMITS[ext];
  if (!limit) return `“${file.name}” isn't supported. Upload a .txt, .md or .docx file.`;
  if (file.size > limit) return `“${file.name}” is larger than ${limit / 1_000_000} MB.`;
  if (file.size === 0) return `“${file.name}” is empty.`;
  return null;
}
