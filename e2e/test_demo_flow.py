"""End-to-end test of the full demo script in a real browser (Playwright).

Runs against a live server (default http://127.0.0.1:8000, override with
E2E_BASE_URL). Alice, Bob and Charlie each get their own browser context,
which is the same as three separate browser sessions.

    cd backend && .venv/Scripts/python -m pytest ../e2e -q
"""

from __future__ import annotations

import os
import re
import uuid
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect, sync_playwright

BASE = os.getenv("E2E_BASE_URL", "http://127.0.0.1:8000")
ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "docs" / "screenshots"
SAMPLES = ROOT / "samples"
TITLE = f"Q4 plan {uuid.uuid4().hex[:4]}"


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


def session(browser: Browser, name: str) -> Page:
    ctx = browser.new_context(viewport={"width": 1280, "height": 860}, reduced_motion="reduce")
    page = ctx.new_page()
    page.goto(f"{BASE}/login")
    page.get_by_role("button", name=re.compile(f"^{name}")).click()
    expect(page.get_by_role("tab", name=re.compile("My documents"))).to_be_visible()
    return page


def shot(page: Page, name: str) -> None:
    SHOTS.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(SHOTS / f"{name}.png"))


def wait_saved(page: Page) -> None:
    expect(page.locator("[data-status]")).to_have_attribute("data-status", "saved", timeout=10_000)


def test_full_demo_flow(browser):
    # 1. Alice signs in.
    alice = session(browser, "Alice")
    shot(alice, "02-home-alice")

    # 2. Alice creates a document and names it.
    alice.get_by_role("button", name="Blank document").click()
    title = alice.get_by_label("Document title")
    expect(title).to_be_focused()
    title.fill(TITLE)
    title.press("Enter")
    doc_url = alice.url
    doc_id = doc_url.rsplit("/", 1)[-1]

    # 3. Alice writes formatted content using the toolbar and shortcuts.
    alice.get_by_label("Text style").select_option("h1")
    alice.keyboard.type("Launch goals")
    alice.keyboard.press("Enter")
    alice.keyboard.press("Control+b")
    alice.keyboard.type("Bold point")
    alice.keyboard.press("Control+b")
    alice.keyboard.type(" then ")
    alice.keyboard.press("Control+u")
    alice.keyboard.type("underlined")
    alice.keyboard.press("Control+u")
    alice.keyboard.type(" and ")
    alice.keyboard.press("Control+i")
    alice.keyboard.type("italic")
    alice.keyboard.press("Control+i")
    alice.keyboard.press("Enter")
    alice.get_by_role("button", name="Bulleted list").click()
    alice.keyboard.type("First bullet")
    alice.keyboard.press("Enter")
    alice.keyboard.type("Second bullet")
    alice.keyboard.press("Enter")
    alice.keyboard.press("Enter")
    alice.get_by_role("button", name="Numbered list").click()
    alice.keyboard.type("Step one")
    wait_saved(alice)
    shot(alice, "03-editor-formatted")

    # 4. Refresh: content, formatting and title persist.
    alice.reload()
    body = alice.locator(".ProseMirror")
    expect(body.locator("h1")).to_have_text("Launch goals")
    expect(body.locator("strong")).to_have_text("Bold point")
    expect(body.locator("u")).to_have_text("underlined")
    expect(body.locator("em")).to_have_text("italic")
    expect(body.locator("ul li")).to_have_count(2)
    expect(body.locator("ol li")).to_have_text(["Step one"])
    expect(alice.get_by_label("Document title")).to_have_value(TITLE)

    # 5. Upload a Markdown file; it becomes an editable document.
    alice.goto(BASE + "/")
    alice.locator("input[type=file]").set_input_files(str(SAMPLES / "meeting-notes.md"))
    expect(alice.locator(".ProseMirror h1")).to_contain_text("Weekly sync")
    expect(alice.locator(".ProseMirror ol li")).to_have_count(3)
    alice.locator(".ProseMirror").click()
    alice.keyboard.press("Control+End")
    alice.keyboard.type(" Edited after import.")
    wait_saved(alice)
    alice.locator("main").evaluate("el => el.scrollTo(0, 0)")
    shot(alice, "04-imported-markdown")

    # 5a. A Word document imports with headings and formatting.
    alice.goto(BASE + "/")
    tag = uuid.uuid4().hex[:4]
    alice.locator("input[type=file]").set_input_files({
        "name": f"project-brief-{tag}.docx",
        "mimeType": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "buffer": (SAMPLES / "project-brief.docx").read_bytes(),
    })
    expect(alice.locator(".ProseMirror h1")).to_have_text("Project brief")
    expect(alice.locator(".ProseMirror h2")).to_have_text("Goals")
    expect(alice.locator(".ProseMirror strong")).to_have_text("Ship sharing and import")
    expect(alice.get_by_label("Document title")).to_have_value(f"project brief {tag}")

    # 5c. Rename from the home page menu.
    alice.goto(BASE + "/")
    alice.get_by_role("button", name=f"More actions for project brief {tag}").click()
    alice.get_by_role("menuitem", name="Rename").click()
    alice.get_by_label("New title").fill(f"Project brief {tag} (from Word)")
    alice.get_by_role("button", name="OK").click()
    expect(alice.get_by_role("link", name=re.compile(rf"Project brief {tag} \(from Word\)"))).to_be_visible()

    # 5b. An unsupported file is rejected with a clear message.
    alice.goto(BASE + "/")
    bad = SHOTS.parent / "not-supported.pdf"
    bad.write_bytes(b"%PDF-1.4")
    alice.locator("input[type=file]").set_input_files(str(bad))
    expect(alice.get_by_role("alert")).to_contain_text(".txt, .md or .docx")
    bad.unlink()

    # 6. Alice shares the document with Bob (and a duplicate share is harmless).
    alice.goto(doc_url)
    alice.get_by_role("button", name="Share").first.click()
    dialog = alice.get_by_role("dialog")
    dialog.get_by_label("Email address").fill("bob@teamdocs.dev")
    dialog.get_by_role("button", name="Share", exact=True).click()
    expect(dialog.locator("li", has_text="bob@teamdocs.dev")).to_be_visible()
    shot(alice, "05-share-dialog")
    dialog.get_by_label("Email address").fill("bob@teamdocs.dev")
    dialog.get_by_role("button", name="Share", exact=True).click()
    expect(alice.get_by_text("already has access")).to_be_visible()
    dialog.get_by_role("button", name="Done").click()

    # 7. Bob sees it under "Shared with me", opens it, edits and saves.
    bob = session(browser, "Bob")
    bob.get_by_role("tab", name=re.compile("Shared with me")).click()
    expect(bob.get_by_role("link", name=re.compile(TITLE))).to_be_visible()
    shot(bob, "06-bob-shared-with-me")
    bob.get_by_role("link", name=re.compile(TITLE)).click()
    # Editors can see who has access but only the owner gets the Share button.
    expect(bob.get_by_role("button", name="Share")).to_have_count(0)
    bob.get_by_role("button", name="See who has access").click()
    expect(bob.get_by_text("Only the owner can change who has access.")).to_be_visible()
    bob.get_by_role("button", name="Done").click()
    bob.locator(".ProseMirror ol li").click()
    bob.keyboard.press("End")
    bob.keyboard.press("Enter")
    bob.keyboard.type("Bob was here")
    wait_saved(bob)

    # 8. Alice reopens and sees Bob's change.
    alice.goto(doc_url)
    expect(alice.locator(".ProseMirror")).to_contain_text("Bob was here")
    expect(alice.get_by_text(re.compile("by Bob"))).to_be_visible()

    # 9. Concurrent edit: Bob saves first; Alice's stale save is refused, not merged over Bob.
    bob.reload()
    alice.locator(".ProseMirror h1").click()
    bob.locator(".ProseMirror h1").click()
    bob.keyboard.press("End")
    bob.keyboard.type(" (Bob)")
    wait_saved(bob)
    alice.keyboard.press("End")
    alice.keyboard.type(" (Alice)")
    expect(alice.get_by_role("alert")).to_contain_text("Load latest version", timeout=10_000)
    shot(alice, "07-conflict-banner")
    alice.get_by_role("button", name="Load latest version").click()
    expect(alice.locator(".ProseMirror h1")).to_have_text("Launch goals (Bob)")

    # 10. Charlie has no access: not listed, blocked in the UI and by the API.
    charlie = session(browser, "Charlie")
    charlie.get_by_role("tab", name=re.compile("Shared with me")).click()
    charlie.wait_for_load_state("networkidle")
    expect(charlie.get_by_role("link", name=re.compile(TITLE))).to_have_count(0)
    charlie.goto(doc_url)
    expect(charlie.get_by_role("heading", name="You need access")).to_be_visible()
    shot(charlie, "08-charlie-no-access")
    api = charlie.request.get(f"{BASE}/api/documents/{doc_id}",
                              headers={"X-User-Id": "00000000-0000-4000-8000-0000000c4a71"})
    assert api.status == 404

    # 11. Viewer role: Alice shares with Charlie as viewer; Charlie can read but not edit.
    alice.get_by_role("button", name="Share").first.click()
    dialog = alice.get_by_role("dialog")
    dialog.get_by_label("Email address").fill("charlie@teamdocs.dev")
    dialog.get_by_label("Role", exact=True).select_option("viewer")
    dialog.get_by_role("button", name="Share", exact=True).click()
    expect(dialog.locator("li", has_text="charlie@teamdocs.dev")).to_be_visible()
    charlie.goto(doc_url)
    expect(charlie.get_by_text("You have view-only access")).to_be_visible()
    expect(charlie.get_by_role("button", name="Bold")).to_be_disabled()
    expect(charlie.locator(".ProseMirror")).to_have_attribute("contenteditable", "false")
    shot(charlie, "09-charlie-viewer")

    # 12. Login screen screenshot for the README.
    fresh = browser.new_context(viewport={"width": 1280, "height": 860}, reduced_motion="reduce").new_page()
    fresh.goto(f"{BASE}/login")
    expect(fresh.get_by_text("Choose an account")).to_be_visible()
    expect(fresh.get_by_role("button", name=re.compile("^Alice"))).to_be_visible()
    shot(fresh, "01-login")
