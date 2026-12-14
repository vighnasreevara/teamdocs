/**
 * Thin fetch wrapper.
 * - Adds the demo identity header and a per-request X-Request-ID (shown in
 *   error toasts so a user report can be matched to server logs).
 * - Turns every non-2xx response into an ApiError with the server's message.
 * - Retries network failures with backoff: free hosting may need ~1 minute
 *   to wake up, and the UI says so instead of failing.
 */
import { getSessionUser } from "./session";
import type { DocumentFull, DocumentList, Share, TiptapDoc, User, Role } from "./types";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public requestId: string | null = null,
    public body: Record<string, unknown> = {},
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export function newRequestId(): string {
  return Math.random().toString(16).slice(2, 10) + Date.now().toString(16).slice(-6);
}

type Opts = { method?: string; body?: unknown; form?: FormData; retries?: number; onRetry?: (n: number) => void };

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

export async function request<T>(path: string, opts: Opts = {}): Promise<T> {
  const { method = "GET", body, form, retries = 0, onRetry } = opts;
  const headers: Record<string, string> = { "X-Request-ID": newRequestId() };
  const user = getSessionUser();
  if (user) headers["X-User-Id"] = user.id;
  if (body !== undefined) headers["Content-Type"] = "application/json";

  for (let attempt = 0; ; attempt++) {
    let res: Response;
    try {
      res = await fetch(path, {
        method,
        headers,
        body: form ?? (body !== undefined ? JSON.stringify(body) : undefined),
      });
    } catch (err) {
      if (attempt < retries) {
        onRetry?.(attempt + 1);
        await sleep(Math.min(1000 * 2 ** attempt, 8000));
        continue;
      }
      throw new ApiError(0, "Can't reach the server. Check your connection and try again.");
    }
    if ((res.status === 502 || res.status === 503) && attempt < retries) {
      onRetry?.(attempt + 1);
      await sleep(Math.min(1000 * 2 ** attempt, 8000));
      continue;
    }
    if (res.status === 204) return undefined as T;
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const detail = typeof data?.detail === "string" ? data.detail : `Request failed (${res.status}).`;
      throw new ApiError(res.status, detail, res.headers.get("X-Request-ID"), data);
    }
    return data as T;
  }
}

export const api = {
  users: (onRetry?: (n: number) => void) => request<User[]>("/api/users", { retries: 6, onRetry }),
  listDocuments: () => request<DocumentList>("/api/documents"),
  getDocument: (id: string) => request<DocumentFull>(`/api/documents/${encodeURIComponent(id)}`),
  createDocument: (title?: string) =>
    request<DocumentFull>("/api/documents", { method: "POST", body: title ? { title } : {} }),
  rename: (id: string, title: string) =>
    request<DocumentFull>(`/api/documents/${encodeURIComponent(id)}`, { method: "PATCH", body: { title } }),
  saveContent: (id: string, content: TiptapDoc, version: number) =>
    request<DocumentFull>(`/api/documents/${encodeURIComponent(id)}`, {
      method: "PATCH",
      body: { content, version },
    }),
  deleteDocument: (id: string) =>
    request<void>(`/api/documents/${encodeURIComponent(id)}`, { method: "DELETE" }),
  importFile: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<DocumentFull>("/api/documents/import", { method: "POST", form });
  },
  listShares: (id: string) => request<Share[]>(`/api/documents/${encodeURIComponent(id)}/shares`),
  share: (id: string, email: string, role: Exclude<Role, "owner">) =>
    request<Share & { created: boolean }>(`/api/documents/${encodeURIComponent(id)}/shares`, {
      method: "POST",
      body: { email, role },
    }),
  changeRole: (id: string, userId: string, role: Exclude<Role, "owner">) =>
    request<Share>(`/api/documents/${encodeURIComponent(id)}/shares/${userId}`, { method: "PATCH", body: { role } }),
  revoke: (id: string, userId: string) =>
    request<void>(`/api/documents/${encodeURIComponent(id)}/shares/${userId}`, { method: "DELETE" }),
};
