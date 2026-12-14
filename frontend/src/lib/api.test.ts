/** FR-04 identity header, error mapping and wake-up retries in the API client. */
import { api, ApiError, request } from "./api";
import { setSessionUser } from "./session";

const alice = { id: "a-1", name: "Alice", email: "alice@teamdocs.dev", color: "#000" };

function mockFetch(...responses: (Response | Error)[]) {
  const fn = vi.fn();
  for (const r of responses) {
    if (r instanceof Error) fn.mockRejectedValueOnce(r);
    else fn.mockResolvedValueOnce(r);
  }
  vi.stubGlobal("fetch", fn);
  return fn;
}

const json = (status: number, body: unknown, headers: Record<string, string> = {}) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json", ...headers } });

afterEach(() => {
  vi.unstubAllGlobals();
  setSessionUser(null);
});

test("sends the signed-in user's id and a request id", async () => {
  setSessionUser(alice);
  const fetchMock = mockFetch(json(200, { owned: [], shared: [] }));
  await api.listDocuments();
  const headers = fetchMock.mock.calls[0]![1].headers;
  expect(headers["X-User-Id"]).toBe("a-1");
  expect(headers["X-Request-ID"]).toMatch(/^[0-9a-f]{8,}$/);
});

test("maps error responses to ApiError with the server message and request id", async () => {
  mockFetch(json(404, { detail: "Document not found or you don't have access to it." }, { "X-Request-ID": "r1" }));
  const err = await api.getDocument("x").catch((e) => e);
  expect(err).toBeInstanceOf(ApiError);
  expect(err.status).toBe(404);
  expect(err.message).toMatch(/don't have access/);
  expect(err.requestId).toBe("r1");
});

test("conflict responses keep extra fields (current_version)", async () => {
  mockFetch(json(409, { detail: "Changed", current_version: 5 }));
  const err = await api.saveContent("d", { type: "doc" }, 4).catch((e) => e);
  expect(err.status).toBe(409);
  expect(err.body.current_version).toBe(5);
});

test("retries network failures while the server wakes up", async () => {
  vi.useFakeTimers();
  const onRetry = vi.fn();
  mockFetch(new TypeError("Failed to fetch"), json(503, {}), json(200, [alice]));
  const promise = request("/api/users", { retries: 3, onRetry });
  await vi.runAllTimersAsync();
  await expect(promise).resolves.toEqual([alice]);
  expect(onRetry).toHaveBeenCalledTimes(2);
  vi.useRealTimers();
});

test("gives a friendly message when the server is unreachable", async () => {
  mockFetch(new TypeError("Failed to fetch"));
  await expect(api.listDocuments()).rejects.toThrow(/Can't reach the server/);
});

test("204 responses resolve to undefined", async () => {
  mockFetch(new Response(null, { status: 204 }));
  await expect(api.deleteDocument("d")).resolves.toBeUndefined();
});
