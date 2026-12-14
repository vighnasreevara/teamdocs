/**
 * Autosave state machine, independent of React so it can be unit-tested.
 *
 * Rules:
 *  - edits are debounced (default 1 s) then saved;
 *  - only one save is in flight; edits made meanwhile trigger one follow-up save;
 *  - every save sends the version it was based on; a 409 stops autosave and
 *    reports a conflict instead of overwriting someone else's work;
 *  - network/server errors keep the edits as "unsaved" and retry with backoff.
 */
export type SaveStatus = "saved" | "unsaved" | "saving" | "error" | "conflict";

export interface SaveResult {
  version: number;
}

export interface AutosaveOptions<T> {
  initialVersion: number;
  save: (content: T, version: number) => Promise<SaveResult>;
  onStatus: (status: SaveStatus, detail?: string) => void;
  isConflict: (err: unknown) => boolean;
  debounceMs?: number;
  retryBaseMs?: number;
}

export class AutosaveController<T> {
  private version: number;
  private pending: T | null = null;
  private inFlight = false;
  private timer: ReturnType<typeof setTimeout> | null = null;
  private failures = 0;
  private stopped = false;
  status: SaveStatus = "saved";

  constructor(private opts: AutosaveOptions<T>) {
    this.version = opts.initialVersion;
  }

  get currentVersion(): number {
    return this.version;
  }

  get dirty(): boolean {
    return this.pending !== null || this.inFlight;
  }

  /** Call on every editor change. */
  change(content: T): void {
    if (this.stopped) return;
    this.pending = content;
    this.setStatus("unsaved");
    this.schedule(this.opts.debounceMs ?? 1000);
  }

  /** Save right away (Ctrl+S, leaving the page). */
  flush(): Promise<void> {
    if (this.timer) clearTimeout(this.timer);
    this.timer = null;
    return this.run();
  }

  dispose(): void {
    this.stopped = true;
    if (this.timer) clearTimeout(this.timer);
  }

  private schedule(ms: number) {
    if (this.timer) clearTimeout(this.timer);
    this.timer = setTimeout(() => {
      this.timer = null;
      void this.run();
    }, ms);
  }

  private setStatus(status: SaveStatus, detail?: string) {
    this.status = status;
    this.opts.onStatus(status, detail);
  }

  private async run(): Promise<void> {
    if (this.stopped || this.inFlight || this.pending === null) return;
    const content = this.pending;
    this.pending = null;
    this.inFlight = true;
    this.setStatus("saving");
    try {
      const result = await this.opts.save(content, this.version);
      this.version = result.version;
      this.failures = 0;
      this.inFlight = false;
      if (this.pending !== null) {
        this.setStatus("unsaved");
        this.schedule(0);
      } else {
        this.setStatus("saved");
      }
    } catch (err) {
      this.inFlight = false;
      if (this.opts.isConflict(err)) {
        this.stopped = true;
        this.pending = content;
        this.setStatus("conflict", err instanceof Error ? err.message : undefined);
        return;
      }
      // Keep the newest edits: only restore ours if nothing newer arrived.
      if (this.pending === null) this.pending = content;
      this.failures += 1;
      this.setStatus("error", err instanceof Error ? err.message : undefined);
      const base = this.opts.retryBaseMs ?? 2000;
      this.schedule(Math.min(base * 2 ** (this.failures - 1), 30000));
    }
  }
}
