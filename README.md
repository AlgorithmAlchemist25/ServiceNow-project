# UniGuide Student Support Portal

UniGuide is a student support triage portal with a Next.js frontend, FastAPI backend, PostgreSQL/Supabase database, private Supabase file storage, and a reusable scikit-learn triage service.

The application includes backend-managed JWT authentication, role and department authorization, AI-assisted concern analysis, explicit student confirmation before ticket creation, linked tickets for multiple concerns, staff workflows, administration, and feedback.

## Important limitation

Public student registration is intentionally disabled. This repository has no university SSO, authoritative student roster verification, or approved email verification provider. Existing students also need individual identity verification before they can sign in. Do not bypass this gate by setting all student records verified.

## Local development

1. Open a PowerShell terminal at the repository root and start the backend with an isolated SQLite database:

   ```powershell
   Set-Location backend
   $env:DATABASE_URL = 'sqlite:///./uniguide_local.db'
   $env:JWT_SECRET_KEY = 'local-dev-only-change-this-to-a-random-value-123456'
   $env:APP_ENV = 'development'
   $env:CORS_ALLOWED_ORIGINS = 'http://localhost:3000'
   .\venv\Scripts\python.exe -m alembic upgrade head
   .\venv\Scripts\python.exe -m app.seed_data
   .\venv\Scripts\python.exe -m uvicorn app.main:app --reload
   ```

2. In a separate terminal at the repository root, start the frontend:

   ```powershell
   npm ci
   $env:NEXT_PUBLIC_API_BASE_URL = 'http://localhost:8000'
   npm run dev
   ```

3. Open `http://localhost:3000`. API documentation is at `http://localhost:8000/docs`.

Detailed setup, API, security, migration, and testing notes are in [`docs/`](docs/).

## Checks

From the repository root:

```powershell
npm test
npm exec -- tsc --noEmit
npm run lint
npm run build
```

From `backend`:

```powershell
.\venv\Scripts\python.exe -m pytest tests -q
```

AI test and authentic training-data requirements are documented in [AI engine setup](docs/ai-engine-setup.md) and [Known limitations](docs/known-limitations.md).

## Deployment status

The repository is prepared for controlled deployment review, but is **not production-ready** until university identity verification is implemented, shared Redis rate limiting is configured, the live PostgreSQL migration lineage is reviewed and rehearsed on a disposable copy, production secrets and CORS are configured, and private storage is validated. No production migration or deployment was performed.
