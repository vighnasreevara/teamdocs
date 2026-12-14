export type Role = "owner" | "editor" | "viewer";

export interface User {
  id: string;
  name: string;
  email: string;
  color: string;
}

export interface TiptapDoc {
  type: "doc";
  content?: TiptapNode[];
}

export interface TiptapNode {
  type: string;
  attrs?: Record<string, unknown>;
  content?: TiptapNode[];
  text?: string;
  marks?: { type: string; attrs?: Record<string, unknown> }[];
}

export interface DocumentSummary {
  id: string;
  title: string;
  owner: User;
  role: Role;
  updated_at: string;
  created_at: string;
  updated_by: User | null;
  shared_with_count: number;
}

export interface DocumentFull extends DocumentSummary {
  content: TiptapDoc;
  version: number;
}

export interface DocumentList {
  owned: DocumentSummary[];
  shared: DocumentSummary[];
}

export interface Share {
  user: User;
  role: Role;
  created_at: string;
}
