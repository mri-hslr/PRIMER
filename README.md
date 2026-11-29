# PRIMER — Curious Learning Lab

PRIMER helps learners explore concepts, practice with adaptive questions, and
see how their understanding develops. The backend is authoritative for
question selection, grading, learning estimates, and adaptive decisions.

## Run locally

1. Use a **local development PostgreSQL database**, not production. Copy
   `.env.example` to `.env`, then set `DATABASE_URL` and a random `JWT_SECRET`
   (at least 32 bytes). Optional tutor support uses `GROQ_API_KEY`.
2. Install backend requirements in a virtual environment:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

3. Apply migrations and import the local question pool into that development
   database:

   ```bash
   python3 backend/scripts/migrate.py
   python3 backend/scripts/import_question_pools.py --apply
   ```

   These commands write to the database named in `DATABASE_URL`; verify it is
   your disposable development/test database before running them. Migration
   `006_user_account_status.sql` is required by the current API.
4. Start Flask from the backend directory:

   ```bash
   cd backend
   python3 app.py
   ```

5. In another terminal, start Vite:

   ```bash
   cd frontend
   npm ci
   npm run dev
   ```

   Open the Vite URL (normally `http://localhost:5173`). Vite proxies `/api`
   requests to Flask at `http://127.0.0.1:5050` by default. Set
   `VITE_API_PROXY_TARGET` if Flask is configured on another local port.

The built frontend can also be served by Flask after `npm run build` creates
`frontend/dist`. Configure deployed frontend origins with `FRONTEND_ORIGINS`.

## Checks

From the repository root, backend unit tests can be run with:

```bash
PYTHONPATH=backend python3 -m unittest discover -s backend/tests -v
```

The database integration tests run only when `PRIMER_TEST_DATABASE_URL` points
to a loopback PostgreSQL database whose name contains `test`, with migrations
001–006 already applied. They never use `DATABASE_URL` and skip otherwise.
Do not point this variable at Neon or another remote database.

From `frontend/`, run `npm run lint` and `npm run build`.

The API details and security boundaries are documented in
[`docs/API_CONTRACT.md`](docs/API_CONTRACT.md). Product and UX guidance lives
in `docs/`.
