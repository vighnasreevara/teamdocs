# AI workflow

How AI tools were used to build TeamDocs, what they got wrong, and how the result was checked.

## Tools

| Tool | Used for |
|---|---|
| Claude Code (Claude Opus 5.5) | Research, architecture, implementation, tests and docs |
| A second model (Claude Sonnet) as a judge | A separate read-only critique of the finished app, with scores and findings |
| Playwright (driven by the agent) | Browser tests of the full demo flow, plus the screenshots in `docs/screenshots/` |

## How the work ran

1. **Research first.** The brief, the email and the blueprint PDFs were read. Hosting claims were checked against vendor pages: Render free sleeps after 15 minutes and its Postgres expires after 30 days; Neon free scales to zero. Ideas came from papers on the same problem (listed below).
2. **Requirements became tests.** Each requirement has a test file named after it (`test_fr01_…` to `test_fr06_…`, `test_nfr_…`), and `ARCHITECTURE.md` maps them in a table. Tests were written next to the code, not afterwards.
3. **Build:** backend first (FastAPI, SQLAlchemy and Postgres or SQLite), then the frontend (React, Tiptap and Tailwind), then observability: JSON logs, request IDs, Prometheus metrics and client error reports.
4. **Judge.** A different model reviewed the running app and the code on its own and scored 11 areas. Each finding was then accepted, rejected or deferred (table below), and the accepted ones were built.
5. **Verify.** All three test suites were run again after every change.

## Ideas taken from research papers

| Source | What we used |
|---|---|
| Zanzibar (Pang et al., USENIX ATC 2019) | Access stored as `(document, user, relation)` tuples. One `authz.require()` check covers every endpoint. |
| Google Docs engineering posts (2010) | The server is the single point that orders saves. Every document has a version number, and a stale save gets 409 instead of overwriting. |
| Peritext (Litt et al., CSCW 2022) and Fugue (Weidner & Kleppmann) | Property-based testing: Hypothesis runs random share, change and revoke sequences against a reference model. |
| Local-first software (Kleppmann et al., Onward! 2019) | Autosave keeps unsaved edits and retries with backoff; it never drops them. |
| Yjs/YATA, Eg-walker | Not built. Recommended for the real-time editing phase (see `ARCHITECTURE.md`). |

## Where the AI was wrong, and how it was caught

| Problem | How it was caught | Fix |
|---|---|---|
| A Mermaid ER diagram used invalid syntax (semicolons) | The diagram failed to render | Rewrote it with valid syntax |
| The first plan did not fit the time box | Self-review against the deadline | Cut scope and moved items to "next steps" |
| The autosave controller was disposed in React StrictMode cleanup, which would stop autosave in development | Code review of the effect lifecycle | The cleanup now only flushes; it does not dispose |
| Naive and UTC timestamps were compared (SQLite drops the time zone) | A backend test raised `TypeError` | A Pydantic validator makes every API timestamp UTC-aware |
| Logs were invisible to the tests because the handler held on to the old `sys.stdout` | The observability tests captured no output | `StdoutHandler` writes to the current `sys.stdout` |
| FastAPI's `/docs` clashed with the app route `/docs/:id` | A manual check in the browser | API docs moved to `/api/docs` |
| A test assertion could never fail (tautology) | Reading the test | Rewrote it with a real expected value |
| Browser-test selectors matched more than one element ("Alice" matched Charlie's hint; "Bob Smith" matched a hidden option) | Playwright strict-mode errors | Anchored the regexes and scoped them to the dialog |
| The browser test assumed an empty database, so a second run against the same server failed | Rerunning the suite | Imported files get a unique name, and the "no access" check looks for this run's document only |
| The first bundle was 227 KB gzipped, over the 200 KB budget | Build output | The editor is lazy-loaded: the home page is about 92 KB and the editor chunk about 137 KB |

## Judge findings and decisions

| Finding | Decision |
|---|---|
| Saved content was not checked on the server (any JSON was accepted) | **Accepted.** `content.py` allows only listed nodes and marks, `http(s)`/`mailto` links, a depth limit and a 2 MB limit. |
| Only `.txt`/`.md` imports; Markdown support was thin | **Accepted.** Added `.docx` import (mammoth, with zip-bomb limits), plus Markdown code blocks, nested lists, quotes and links. |
| Non-owners saw a Share button that did not work for them | **Accepted.** Only the owner sees Share; others get "See who has access". |
| The native datalist arrow in the share dialog looked out of place | **Accepted.** Replaced with suggestion chips. |
| `/metrics` was open to anyone | **Accepted.** Optional bearer token (`METRICS_TOKEN`). |
| No way to rename from the home page | **Accepted.** Added Rename to the ⋮ menu. |
| Screenshots caught animations mid-way and were not scrolled to the top | **Accepted.** Reduced motion and scroll-to-top in the tests. |
| Unused config values | **Accepted.** Removed. |
| Renaming should bump the document version | **Rejected.** It would cause false save conflicts. Titles are last-write-wins, as in Google Docs, and this is documented. |
| No UI test for import errors | **Already covered** by the browser test that uploads a `.pdf`. |
| Assessment PDFs sit in the project root | **Not done.** These are the candidate's own files. |

Scores (0–10) before the changes: requirement coverage 6, editing 7, visual design 8, sharing 8.5, upload 6, persistence 7, code 8, tests 8, observability 8.5, security 6, accessibility 6. The judge started before the README and Dockerfile existed. The judge was not run again after the changes.

## How correctness was checked

The latest run, on the same machine:

- Backend: `pytest`, **91 passed**. Includes the Hypothesis property test for access control.
- Frontend: `vitest`, **39 passed**. `tsc -b && vite build` succeeds.
- Browser: Playwright `e2e/test_demo_flow.py`, **1 passed** (about 18 s). It covers the full flow with three users: create, format, reload, Markdown and Word import, rename, rejecting a bad file, sharing, a viewer, a user without access, and a save conflict.

Deployment: the Docker image was built and run locally against Postgres 17, and the browser test passed against it. It is deployed on Render with Supabase Postgres, and the browser test also passes against the live URL, https://teamdocs-lq5b.onrender.com. The first deploy failed because a placeholder was left in the database URL; the Render logs showed it, and it was fixed by resetting the password.
