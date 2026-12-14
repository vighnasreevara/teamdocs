/** FR-01 save / FR-06 no silent overwrite: autosave behaviour. */
import { AutosaveController, type SaveStatus } from "./autosave";

class Conflict extends Error {}

function setup(save: (c: string, v: number) => Promise<{ version: number }>) {
  const statuses: SaveStatus[] = [];
  const ctl = new AutosaveController<string>({
    initialVersion: 1,
    save,
    isConflict: (e) => e instanceof Conflict,
    onStatus: (s) => statuses.push(s),
    debounceMs: 1000,
    retryBaseMs: 2000,
  });
  return { ctl, statuses };
}

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

test("debounces rapid edits into one save with the latest content", async () => {
  const save = vi.fn(async (_c: string, v: number) => ({ version: v + 1 }));
  const { ctl, statuses } = setup(save);
  ctl.change("a");
  ctl.change("ab");
  ctl.change("abc");
  expect(save).not.toHaveBeenCalled();
  await vi.advanceTimersByTimeAsync(1000);
  expect(save).toHaveBeenCalledTimes(1);
  expect(save).toHaveBeenCalledWith("abc", 1);
  expect(ctl.currentVersion).toBe(2);
  expect(statuses.at(-1)).toBe("saved");
  expect(ctl.dirty).toBe(false);
});

test("sends the new version on the next save", async () => {
  const save = vi.fn(async (_c: string, v: number) => ({ version: v + 1 }));
  const { ctl } = setup(save);
  ctl.change("one");
  await vi.advanceTimersByTimeAsync(1000);
  ctl.change("two");
  await vi.advanceTimersByTimeAsync(1000);
  expect(save.mock.calls.map((c) => c[1])).toEqual([1, 2]);
});

test("only one save in flight; edits during a save cause one follow-up save", async () => {
  let resolve!: (v: { version: number }) => void;
  const save = vi
    .fn()
    .mockImplementationOnce(() => new Promise((r) => (resolve = r)))
    .mockImplementation(async (_c: string, v: number) => ({ version: v + 1 }));
  const { ctl } = setup(save);
  ctl.change("first");
  await vi.advanceTimersByTimeAsync(1000);
  ctl.change("second");
  ctl.change("third");
  await vi.advanceTimersByTimeAsync(1000);
  expect(save).toHaveBeenCalledTimes(1); // still waiting on the first
  resolve({ version: 2 });
  await vi.advanceTimersByTimeAsync(0);
  expect(save).toHaveBeenCalledTimes(2);
  expect(save).toHaveBeenLastCalledWith("third", 2);
});

test("a 409 conflict stops autosave instead of overwriting", async () => {
  const save = vi.fn(async () => {
    throw new Conflict("Changed by someone else");
  });
  const { ctl, statuses } = setup(save);
  ctl.change("mine");
  await vi.advanceTimersByTimeAsync(1000);
  expect(statuses.at(-1)).toBe("conflict");
  ctl.change("more");
  await vi.advanceTimersByTimeAsync(10_000);
  expect(save).toHaveBeenCalledTimes(1);
});

test("network errors keep edits and retry with backoff", async () => {
  const save = vi
    .fn()
    .mockRejectedValueOnce(new Error("offline"))
    .mockImplementation(async (_c: string, v: number) => ({ version: v + 1 }));
  const { ctl, statuses } = setup(save);
  ctl.change("draft");
  await vi.advanceTimersByTimeAsync(1000);
  expect(statuses.at(-1)).toBe("error");
  expect(ctl.dirty).toBe(true);
  await vi.advanceTimersByTimeAsync(2000);
  expect(save).toHaveBeenCalledTimes(2);
  expect(save).toHaveBeenLastCalledWith("draft", 1);
  expect(statuses.at(-1)).toBe("saved");
});

test("flush saves immediately (Ctrl+S)", async () => {
  const save = vi.fn(async (_c: string, v: number) => ({ version: v + 1 }));
  const { ctl } = setup(save);
  ctl.change("now");
  await ctl.flush();
  expect(save).toHaveBeenCalledWith("now", 1);
});

test("flush with nothing pending does not call the server", async () => {
  const save = vi.fn(async (_c: string, v: number) => ({ version: v + 1 }));
  const { ctl } = setup(save);
  await ctl.flush();
  expect(save).not.toHaveBeenCalled();
});
