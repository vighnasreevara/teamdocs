/**
 * Demo session: remembers which seeded user is "signed in".
 * This is NOT authentication — see README "Demo authentication".
 */
import type { User } from "./types";

const KEY = "teamdocs.user";

export function getSessionUser(): User | null {
  try {
    const raw = localStorage.getItem(KEY);
    return raw ? (JSON.parse(raw) as User) : null;
  } catch {
    return null;
  }
}

export function setSessionUser(user: User | null): void {
  if (user) localStorage.setItem(KEY, JSON.stringify(user));
  else localStorage.removeItem(KEY);
}
