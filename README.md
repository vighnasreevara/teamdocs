# TeamDocs

A lightweight collaborative document editor inspired by Google Docs. You can create, format, import and share documents, with access control enforced on the server.

![Editor](docs/screenshots/03-editor-formatted.png)

| | |
| --- | --- |
| **Live URL** | **https://teamdocs-lq5b.onrender.com** (Render free + Supabase Postgres). The first request after 15 idle minutes takes about a minute while the server wakes. |
| **Walkthrough video** | https://drive.google.com/file/d/1I9BMvcoITdMPddDHzcyWyA3Wsq5F23tA/view?usp=sharing (4:30) |
| **Demo users** | Alice (`alice@teamdocs.dev`), Bob (`bob@teamdocs.dev`), Charlie (`charlie@teamdocs.dev`). Pick one on the sign-in screen; no password. |
| **Supported uploads** | `.txt`, `.md` / `.markdown` (UTF-8, up to 1 MB) and `.docx` (up to 5 MB; images are dropped) |

## What it does

- **Documents:** create, rename (click the title, or use ⋮ → Rename on the home page), edit, autosave (about 1 s after you stop typing; Ctrl+S saves now), reopen, delete (owner only).
- **Rich text:** bold, italic, underline, Normal text / Heading 1–3, bulleted and numbered lists, alignment, clear formatting, and undo/redo. Shortcuts match Google Docs (Ctrl+B/I/U, Ctrl+Shift+7/8). Typing `# ` or `- ` also works.
- **File import:** a `.txt` file becomes paragraphs. A `.md` file keeps headings, nested lists, quotes, code blocks, links, **bold**, *italic* and ~~strike~~. A `.docx` file keeps headings, paragraphs, lists, links and bold/italic/underline. The result is a normal editable document owned by you. Try the files in `samples/`.
- **Sharing:** every document has one owner. The owner shares by email as **Editor** or **Viewer**, can change roles, and can remove access. Collaborators can see who has access but cannot change it. The home page separates **My documents** from **Shared with me**. Viewers get a read-only editor.
- **Data safety:** each save sends the version it was based on. If someone else saved first, the save is refused (HTTP 409) and you are asked to load the latest version, instead of silently overwriting their work.
- **Export:** download any document as Markdown.
- **Observability:** JSON logs with request IDs, Prometheus metrics at `/metrics`, a health check at `/api/health`, and browser errors reported to the server.

## Run locally

Requirements: Python 3.11+ and Node 20+.

```bash
# 1. Backend (http://127.0.0.1:8000)
cd backend
python -m venv .venv
.venv/Scripts/activate            # Windows (macOS/Linux: source .venv/bin/activate)
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000

# 2. Frontend with hot reload (http://localhost:5173, proxies /api to :8000)
cd frontend
npm install
npm run dev
```

The default database is a SQLite file, `backend/teamdocs.db`, created automatically and seeded with the three demo users.

**Single-process mode (like production):** run `npm run build` in `frontend/`, then start the backend. FastAPI serves the built app at http://127.0.0.1:8000.

### Environment variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///backend/teamdocs.db` | Postgres in production (`postgresql://…`; `postgres://` is accepted too) |
| `LOG_LEVEL` | `INFO` | Log level |
| `LOG_FORMAT` | `json` | `json` for production, `text` for readable local logs |
| `CORS_ORIGINS` | `http://localhost:5173` | Only needed if the frontend runs on another origin |
| `STATIC_DIR` | `frontend/dist` | Where the built frontend lives |
| `SEED_DEMO_USERS` | `true` | Seed Alice, Bob and Charlie on startup |
| `METRICS_TOKEN` | _(empty)_ | If set, `/metrics` requires `Authorization: Bearer <token>` |

See `.env.example`.

## Tests

```bash
cd backend && .venv/Scripts/python -m pytest -q          # API, authz, import, persistence, observability, property-based
cd frontend && npm test                                  # autosave, API client, toolbar, share dialog, markdown export
# End-to-end (needs a running server on :8000 and `python -m playwright install chromium`):
cd backend && .venv/Scripts/python -m pytest ../e2e -q
```

Test files are named after the requirement they verify (`test_fr05_sharing.py` and so on). The full requirement-to-test map is in [ARCHITECTURE.md](ARCHITECTURE.md#requirements-traceability).

## Deploy

One Docker image serves both the API and the frontend.

1. Create a free **Supabase** project. Under **Connect**, copy the **Session pooler** connection string (port 5432) and put your database password in it. Don't use the direct connection: it is IPv6-only and Render can't reach it.
2. On **Render**, create a new **Blueprint** from this repository (`render.yaml`). It sets up one free Docker web service with health check `/api/health`.
3. Set `DATABASE_URL` to the Supabase string. Tables, Row Level Security and the demo users are created on first start.
4. Optional: add a repository variable `LIVE_URL` on GitHub. `.github/workflows/keepalive.yml` then opens the health check once a day, so the free Supabase project isn't paused for inactivity.

The app turns on Row Level Security for its tables. Supabase publishes tables through its own REST API, and with RLS on and no policies, that API can't read them. The app connects as the table owner, so it isn't affected. Any Postgres works: Neon, or a local one, with the same `DATABASE_URL`.

On Render's free plan the service sleeps after 15 minutes idle, so the first request can take about a minute. The sign-in screen says so while it waits.

## Demo authentication: read this

Signing in means choosing a seeded user. The browser then sends that user's ID in an `X-User-Id` header. The server checks that header against its database and enforces every permission on every request, so Charlie really cannot read Alice's documents through the UI or the API. But anyone can *claim* to be any user. This is demo identity, not authentication. In production only `deps.current_user()` changes (OIDC sign-in with a session cookie); the authorization code stays the same.

## Known limitations

- No real-time co-editing: two people editing at once get a "newer version available" prompt instead of a merge. See ARCHITECTURE.md for the Yjs-based plan.
- Comments, version history and link sharing are not built. Images inside `.docx` files are not imported.
- Renaming is last-write-wins, as in Google Docs. Only content saves are version-checked.
- No migrations tool: tables are created on startup (`create_all`). Fine for this schema; Alembic would come next.
