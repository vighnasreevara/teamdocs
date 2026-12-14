# Submission

**Live app:** https://teamdocs-lq5b.onrender.com (sign in as Alice, Bob or Charlie; no passwords). The first load after idle can take about a minute.

**Repository:** https://github.com/vighnasreevara/teamdocs

**Walkthrough video (4:30):** https://drive.google.com/file/d/1I9BMvcoITdMPddDHzcyWyA3Wsq5F23tA/view?usp=sharing

**Google Drive folder:** https://drive.google.com/drive/folders/1JpT685URlCHNJ1QCsB5gGoMzXhcZMBo6?usp=sharing

## Included

| Path | What it is |
|---|---|
| `backend/` | FastAPI app, SQLAlchemy models, access checks, import, observability, and 91 tests |
| `frontend/` | React + Tiptap editor in the style of Google Docs, and 39 tests |
| `e2e/test_demo_flow.py` | Playwright browser test of the full flow with three users |
| `docs/screenshots/` | Screenshots taken by the browser test |
| `samples/` | Files to try importing: `.md`, `.txt` and `.docx` |
| `README.md` | Setup, demo users, features, tests, how to deploy, limitations |
| `ARCHITECTURE.md` | Design, diagrams, data model, requirement-to-test table |
| `AI_WORKFLOW.md` | How AI was used, its mistakes and fixes, the second-model review |
| `Dockerfile`, `render.yaml`, `.env.example` | Deployment setup: built and tested locally on Postgres 17, and deployed live on Render + Supabase |
| `VIDEO_URL.txt` | Link to the 4:30 walkthrough video (`teamdocs-walkthrough.mp4`, also in the Drive folder) |

## Works (checked by tests)

Verified on the live site: the full Playwright flow (`e2e/test_demo_flow.py`) passes against https://teamdocs-lq5b.onrender.com. Locally: 91 backend tests, 39 frontend tests, and the same browser test against the Docker image on Postgres 17.


- Create, open, rename and delete documents. Rich text: headings, bold, italic, underline, alignment, lists.
- Autosave, plus a version check: a stale save shows a conflict banner instead of overwriting.
- Import `.txt`, `.md` and `.docx` with size limits. Server-side checks on file content and type.
- Share by email as editor or viewer, change roles, remove access. Viewers get a read-only editor. Users without access get 404.
- JSON logs with request IDs, Prometheus `/metrics`, a health check, and browser error reports.

## Not done

- No real-time co-editing, comments, version history or link sharing.
- Demo sign-in only: pick one of three seeded users, no passwords.
- Images in `.docx` files are dropped. No database migrations (tables are created at startup).

## Next 2–4 hours

1. Add Alembic migrations and rate limits on import and share.
2. Start real-time editing with Yjs on top of the current version check.
3. Version history and comments; proper sign-in (OIDC).
