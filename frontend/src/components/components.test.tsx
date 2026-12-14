/** UI requirement tests: FR-02 toolbar, FR-05 share dialog, FR-07 states. */
import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useEditor } from "@tiptap/react";
import StarterKit from "@tiptap/starter-kit";
import TextAlign from "@tiptap/extension-text-align";
import type { Editor } from "@tiptap/react";
import { SaveIndicator } from "./SaveIndicator";
import { ShareDialog } from "./ShareDialog";
import { ToastProvider } from "./Toast";
import { Toolbar } from "./Toolbar";
import { api } from "../lib/api";

const alice = { id: "a", name: "Alice Johnson", email: "alice@teamdocs.dev", color: "#1a73e8" };
const bob = { id: "b", name: "Bob Smith", email: "bob@teamdocs.dev", color: "#e8710a" };

afterEach(() => vi.restoreAllMocks());

// ---- FR-07 save status ----------------------------------------------------
test.each([
  ["saved", "All changes saved"],
  ["saving", "Saving…"],
  ["unsaved", "Unsaved changes"],
  ["error", "Couldn't save — retrying"],
  ["conflict", "Newer version available"],
] as const)("save indicator shows %s", (status, text) => {
  render(<SaveIndicator status={status} />);
  expect(screen.getByRole("status")).toHaveTextContent(text);
});

test("save indicator shows view-only for viewers", () => {
  render(<SaveIndicator status="saved" readOnly />);
  expect(screen.getByText("View only")).toBeInTheDocument();
});

// ---- FR-02 toolbar --------------------------------------------------------
let editorRef: Editor | null = null;
function Harness({ readOnly = false }: { readOnly?: boolean }) {
  const editor = useEditor({
    extensions: [StarterKit, TextAlign.configure({ types: ["heading", "paragraph"] })],
    content: "<p>hello world</p>",
    immediatelyRender: true,
  });
  editorRef = editor;
  return editor ? <Toolbar editor={editor} readOnly={readOnly} /> : null;
}

test.each([
  ["Bold", "bold"],
  ["Italic", "italic"],
  ["Underline", "underline"],
])("%s button applies the %s mark to the selection", async (label, mark) => {
  render(<Harness />);
  act(() => {
    editorRef!.commands.selectAll();
  });
  await userEvent.click(screen.getByRole("button", { name: label }));
  const json = JSON.stringify(editorRef!.getJSON());
  expect(json).toContain(`"type":"${mark}"`);
  expect(screen.getByRole("button", { name: label })).toHaveAttribute("aria-pressed", "true");
});

test("list buttons create bulleted and numbered lists", async () => {
  render(<Harness />);
  act(() => {
    editorRef!.commands.selectAll();
  });
  await userEvent.click(screen.getByRole("button", { name: "Bulleted list" }));
  expect(editorRef!.getJSON().content?.[0]?.type).toBe("bulletList");
  await userEvent.click(screen.getByRole("button", { name: "Numbered list" }));
  expect(editorRef!.getJSON().content?.[0]?.type).toBe("orderedList");
});

test("text style select applies headings", async () => {
  render(<Harness />);
  await userEvent.selectOptions(screen.getByLabelText("Text style"), "h2");
  expect(editorRef!.getJSON().content?.[0]).toMatchObject({ type: "heading", attrs: { level: 2 } });
});

test("toolbar is disabled for viewers", () => {
  render(<Harness readOnly />);
  expect(screen.getByRole("button", { name: "Bold" })).toBeDisabled();
  expect(screen.getByLabelText("Text style")).toBeDisabled();
});

// ---- FR-05 share dialog ---------------------------------------------------
function renderShare(isOwner: boolean) {
  return render(
    <ToastProvider>
      <ShareDialog docId="d1" title="Q4 plan" me={alice} isOwner={isOwner} onClose={() => undefined} />
    </ToastProvider>,
  );
}

test("owner sees the invite form and the access list", async () => {
  vi.spyOn(api, "listShares").mockResolvedValue([{ user: alice, role: "owner", created_at: "" }]);
  vi.spyOn(api, "users").mockResolvedValue([alice, bob]);
  renderShare(true);
  expect(screen.getByLabelText("Email address")).toBeInTheDocument();
  expect(await screen.findByText("Alice Johnson")).toBeInTheDocument();
  expect(screen.getByText("(you)")).toBeInTheDocument();
});

test("owner shares by email with the chosen role", async () => {
  vi.spyOn(api, "listShares")
    .mockResolvedValueOnce([{ user: alice, role: "owner", created_at: "" }])
    .mockResolvedValue([
      { user: alice, role: "owner", created_at: "" },
      { user: bob, role: "viewer", created_at: "" },
    ]);
  vi.spyOn(api, "users").mockResolvedValue([alice, bob]);
  const shareSpy = vi.spyOn(api, "share").mockResolvedValue({ user: bob, role: "viewer", created_at: "", created: true });
  renderShare(true);
  await userEvent.type(screen.getByLabelText("Email address"), "bob@teamdocs.dev");
  await userEvent.selectOptions(screen.getByLabelText("Role"), "viewer");
  await userEvent.click(screen.getByRole("button", { name: "Share" }));
  expect(shareSpy).toHaveBeenCalledWith("d1", "bob@teamdocs.dev", "viewer");
  expect(await screen.findByText("Bob Smith")).toBeInTheDocument();
});

test("invalid email shows an inline error and does not call the API", async () => {
  vi.spyOn(api, "listShares").mockResolvedValue([]);
  vi.spyOn(api, "users").mockResolvedValue([]);
  const shareSpy = vi.spyOn(api, "share");
  renderShare(true);
  await userEvent.type(screen.getByLabelText("Email address"), "bob");
  await userEvent.click(screen.getByRole("button", { name: "Share" }));
  expect(screen.getByRole("alert")).toHaveTextContent("valid email");
  expect(shareSpy).not.toHaveBeenCalled();
});

test("server errors (e.g. unknown user) are shown inline", async () => {
  vi.spyOn(api, "listShares").mockResolvedValue([]);
  vi.spyOn(api, "users").mockResolvedValue([]);
  const { ApiError } = await import("../lib/api");
  vi.spyOn(api, "share").mockRejectedValue(new ApiError(404, "No TeamDocs user has the email dana@x.dev."));
  renderShare(true);
  await userEvent.type(screen.getByLabelText("Email address"), "dana@x.dev");
  await userEvent.click(screen.getByRole("button", { name: "Share" }));
  await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("No TeamDocs user"));
});

test("non-owners see who has access but cannot change it", async () => {
  vi.spyOn(api, "listShares").mockResolvedValue([
    { user: alice, role: "owner", created_at: "" },
    { user: bob, role: "editor", created_at: "" },
  ]);
  render(
    <ToastProvider>
      <ShareDialog docId="d1" title="Q4 plan" me={bob} isOwner={false} onClose={() => undefined} />
    </ToastProvider>,
  );
  expect(screen.getByText("Only the owner can change who has access.")).toBeInTheDocument();
  expect(screen.queryByLabelText("Email address")).not.toBeInTheDocument();
  expect(await screen.findByText("Bob Smith")).toBeInTheDocument();
  expect(screen.queryByRole("combobox", { name: /Role for/ })).not.toBeInTheDocument();
});

test("suggestion chips fill the email field (no native datalist)", async () => {
  vi.spyOn(api, "listShares").mockResolvedValue([{ user: alice, role: "owner", created_at: "" }]);
  vi.spyOn(api, "users").mockResolvedValue([alice, bob]);
  renderShare(true);
  await userEvent.click(await screen.findByRole("button", { name: /Bob Smith/ }));
  expect(screen.getByLabelText("Email address")).toHaveValue("bob@teamdocs.dev");
  expect(document.querySelector("datalist")).toBeNull();
});
