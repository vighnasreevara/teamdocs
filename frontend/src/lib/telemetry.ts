/** Report uncaught browser errors to the backend so they appear in server logs and metrics. */

let installed = false;
let sent = 0;
const MAX_REPORTS = 20; // per page load: never flood the server

export function reportClientError(message: string, extra: { source?: string; stack?: string } = {}): void {
  if (sent >= MAX_REPORTS) return;
  sent += 1;
  const body = JSON.stringify({
    message: message.slice(0, 2000),
    source: extra.source?.slice(0, 500),
    stack: extra.stack?.slice(0, 8000),
    url: location.pathname.slice(0, 500),
  });
  try {
    if (navigator.sendBeacon) {
      navigator.sendBeacon("/api/telemetry/client-errors", new Blob([body], { type: "application/json" }));
      return;
    }
  } catch {
    /* fall through */
  }
  void fetch("/api/telemetry/client-errors", { method: "POST", body, headers: { "Content-Type": "application/json" } }).catch(
    () => undefined,
  );
}

export function installErrorReporting(): void {
  if (installed) return;
  installed = true;
  window.addEventListener("error", (e) =>
    reportClientError(e.message || "Unknown error", { source: e.filename, stack: e.error?.stack }),
  );
  window.addEventListener("unhandledrejection", (e) => {
    const reason = e.reason as { message?: string; stack?: string } | undefined;
    reportClientError(reason?.message ?? String(e.reason), { source: "unhandledrejection", stack: reason?.stack });
  });
}
