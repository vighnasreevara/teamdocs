# Submission

## Included

| Path | What it is |
|---|---|
| `backend/` | FastAPI app, SQLAlchemy models, access checks, import, observability, and 90 tests |
| `frontend/` | React + Tiptap editor in the style of Google Docs, and 39 tests |
| `e2e/test_demo_flow.py` | Playwright browser test of the full flow with three users |
| `docs/screenshots/` | Screenshots taken by the browser test |
| `samples/` | Files to try importing: `.md`, `.txt` and `.docx` |
| `README.md` | Setup, demo users, features, tests, how to deploy, limitations |
| `ARCHITECTURE.md` | Design, diagrams, data model, requirement-to-test table |
| `AI_WORKFLOW.md` | How AI was used, its mistakes and fixes, the second-model review |
| `Dockerfile`, `render.yaml`, `.env.example` | Deployment setup (not yet tested, see below) |
| `VIDEO_URL.txt` | Placeholder for the walkthrough video link |

## Works (checked by tests)

- Create, open, rename and delete documents. Rich text: headings, bold, italic, underline, alignment, lists.
- Autosave, plus a version check: a stale save shows a conflict banner instead of overwriting.
- Import `.txt`, `.md` and `.docx` with size limits. Server-side checks on file content and type.
- Share by email as editor or viewer, change roles, remove access. Viewers get a read-only editor. Users without access get 404.
- JSON logs with request IDs, Prometheus `/metrics`, a health check, and browser error reports.

## Not done

- **No live deployment.** There is no public URL yet.
- **Docker image not built or run.** The Docker daemon was not running on this machine.
- **No walkthrough video yet.** `VIDEO_URL.txt` is a placeholder.
- No real-time co-editing, comments, version history or link sharing.
- Demo sign-in only: pick one of three seeded users, no passwords.
- Images in `.docx` files are dropped. No database migrations (tables are created at startup).

## Next 2–4 hours

1. Build and run the Docker image, deploy to Render with Supabase Postgres, and put the URL in the README.
2. Record the walkthrough video.
3. Add Alembic migrations and rate limits on import and share.
4. Start real-time editing with Yjs on top of the current version check.
