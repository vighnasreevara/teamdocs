# TeamDocs: architecture note

## What I prioritized and why

The assignment rewards a coherent, working product slice over feature count. I put the effort into four things reviewers can verify:

1. **Correct access control, enforced on the server.** One function (`authz.require`) decides every read, write and share, and a property-based test hammers it with random share/role/revoke sequences.
2. **Never losing or silently overwriting work.** Content is stored as lossless Tiptap JSON. Saves are compare-and-swap on a version number, so a stale save gets 409 instead of overwriting newer work.
3. **An editor that feels like Google Docs,** but simpler: paged canvas, pill toolbar, inline title, autosave status, familiar shortcuts.
4. **Operability:** structured logs, request IDs, metrics, a health check and client error reporting, so a deployed instance can be debugged.

**Deliberately cut:** real-time co-editing, comments, version history, real authentication. Each is a well-understood next step (see the last section). None would make the core flow more correct.

## System

```mermaid
flowchart LR
  B[Browser: React + Tiptap] -->|HTTPS JSON, X-User-Id, X-Request-ID| API[FastAPI]
  API --> AUTHZ[authz.require: relation tuples]
  API --> SVC[services: documents, sharing]
  API --> IMP[importer: txt/md to Tiptap JSON]
  SVC --> DB[(Postgres / SQLite)]
  AUTHZ --> DB
  API --> OBS[JSON logs + /metrics]
```

One process serves the API (`/api/*`), metrics (`/metrics`) and the built single-page app. That means one deploy, one URL, and no CORS in production.

| Layer | Choice | Why |
| --- | --- | --- |
| Editor | Tiptap v3 (ProseMirror) | Mature schema-based editor; StarterKit covers every required format |
| Frontend | React 19, Vite, Tailwind v4, lucide icons | Fast to build and small; the editor route is lazy-loaded (home page about 92 KB gzipped) |
| API | FastAPI + Pydantic v2 | Typed validation and one error shape (`{"detail": "..."}`) |
| Data | SQLAlchemy 2; SQLite locally, Postgres in production | Zero-setup locally; `JSON` becomes `JSONB` on Postgres automatically |
| Hosting | One Docker image (Render free) + Supabase Postgres (free, session pooler) | Free for reviewers. Unlike Render's own free Postgres, the data does not expire after 30 days. A daily health check stops Supabase pausing the project. |

## Data model

```mermaid
erDiagram
  USERS ||--o{ RELATION_TUPLES : "has role on"
  DOCUMENTS ||--o{ RELATION_TUPLES : "is shared via"
  USERS {
    string id PK
    string name
    string email UK
    string color
  }
  DOCUMENTS {
    string id PK
    string title
    json content "Tiptap JSON (JSONB on Postgres)"
    int version "optimistic concurrency"
    datetime created_at
    datetime updated_at
    string updated_by FK
  }
  RELATION_TUPLES {
    string document_id PK
    string user_id PK
    string relation "owner | editor | viewer"
    datetime created_at
  }
```

Ownership and sharing are both rows of `(document, relation, user)`, the relation-tuple model from Google's Zanzibar paper. Because the primary key is `(document_id, user_id)`, a duplicate share cannot exist. Roles inherit: owner ⊃ editor ⊃ viewer.

| Permission | Needs |
| --- | --- |
| read, list who has access | viewer |
| edit content, rename | editor |
| share, change role, revoke, delete | owner |

Users without any role get **404, not 403**, so document IDs don't leak. Users who can see a document but lack the role get 403.

## Key flows

**Save (optimistic concurrency):**

```mermaid
sequenceDiagram
  participant E as Editor (autosave)
  participant A as API
  participant D as DB
  E->>E: edits debounced 1 s
  E->>A: PATCH /api/documents/{id} {content, version: n}
  A->>A: require(user, doc, WRITE)
  A->>D: UPDATE ... SET version=n+1 WHERE id=? AND version=n
  alt row updated
    A-->>E: 200 {version: n+1}
  else someone saved first
    A-->>E: 409 {current_version}
    E->>E: stop autosave, show "Load latest version"
  end
```

The autosave controller (`frontend/src/lib/autosave.ts`) keeps one save in flight, coalesces edits made meanwhile, retries network errors with backoff, and stops on a conflict.

**Import:** extensions are allow-listed (`.txt`, `.md`, `.docx`), with size caps of 1 MB for text and 5 MB for `.docx`. For text, binary content is rejected and UTF-8 is decoded (BOM-tolerant); Markdown is parsed line by line, never as HTML. For `.docx`, a zip-bomb guard checks unpacked size and entry count, then mammoth converts to HTML and an allow-list converter turns that into Tiptap nodes (scripts dropped, links must be http/https/mailto).

**Content validation:** every stored document must pass `app/content.py`. It allows only the editor's node and mark types and their attributes, heading levels 1–6, safe link schemes, a nesting depth of 24 or less, and 2 MB or less. A crafted API call therefore cannot store content that would break the editor for collaborators.

## Observability

| Signal | Where |
| --- | --- |
| Structured JSON logs; every line carries `request_id` and `user_id`; document text is never logged | `app/observability.py` |
| `X-Request-ID` accepted or generated, echoed in responses, shown in UI error toasts as "ref …" | middleware + `Toast.tsx` |
| Prometheus: request rate, errors, latency per route template; documents created, saves (ok/conflict), shares, imports, authz denials, client errors | `/metrics`, `app/metrics.py` |
| Health with database check | `GET /api/health` (503 if DB down) |
| Browser errors and React crashes reported to the server | `frontend/src/lib/telemetry.ts` → `POST /api/telemetry/client-errors` |

## Requirements traceability

| Requirement | Implementation | Tests |
| --- | --- | --- |
| FR-01 create, rename, edit, save, reopen | `services.py`, `EditorPage.tsx`, `autosave.ts` | `test_fr01_document_management.py`, `autosave.test.ts`, e2e steps 2–4 |
| FR-02 bold/italic/underline, headings, lists | Tiptap StarterKit, `Toolbar.tsx` | `test_fr02_rich_text.py`, `components.test.tsx` (toolbar), e2e step 3–4 |
| FR-03 upload .txt/.md/.docx | `importer.py`, `content.py`, `POST /api/documents/import`, `checkImportFile` | `test_fr03_file_import.py`, `test_fr03_import_formats.py`, `format.test.ts`, e2e steps 5–5c |
| FR-04 seeded users | `seed.py`, `deps.current_user`, `LoginPage.tsx` | `test_fr04_users.py`, `api.test.ts` |
| FR-05 owner, share, owned vs shared, access denied | `authz.py`, sharing services, `ShareDialog.tsx`, `HomePage.tsx` tabs | `test_fr05_sharing.py`, `test_property_access_control.py`, `components.test.tsx`, e2e steps 6–11 |
| FR-06 persistence, timestamps, no silent overwrite | DB + version column | `test_fr06_persistence.py` (incl. restart), e2e step 9 |
| FR-07 save status, loading/empty/error states | `SaveIndicator`, skeletons, empty states, toasts | `components.test.tsx` |
| NFR validation and errors | Pydantic schemas, `content.py` schema allow-list, one error shape | `test_nfr_content_validation.py` and across all backend tests |
| NFR observability | `observability.py`, `metrics.py` | `test_nfr_observability.py` |

## Ideas taken from research

| Source | Used for |
| --- | --- |
| Zanzibar (Pang et al., USENIX ATC 2019) | Relation tuples with role inheritance; one `require()` check; 404 vs 403 |
| Google Docs engineering posts (2010): the document as a revision log behind one ordering server | Server is the single source of truth; version number orders saves |
| Peritext (CSCW 2022), Fugue: validate collaboration models with randomized operation sequences | Hypothesis property test of access control |
| Local-first software (Kleppmann et al. 2019) | Autosave keeps unsaved edits and retries instead of dropping them |

## What I'd build next (2–4 hours)

1. Real-time co-editing with Yjs (`@tiptap/extension-collaboration`) and a WebSocket relay per document. The Phase 1 JSON becomes the first snapshot, so no data migration is needed.
2. Version history: snapshot on every Nth save; restore writes a new version.
3. Real sign-in (OIDC); only `current_user()` changes.
4. Alembic migrations, plus rate limiting on writes and imports.
