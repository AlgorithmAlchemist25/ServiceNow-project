# Backend setup

## Requirements

- Python 3.10 or newer supported by the locked scikit-learn artifact stack (Python 3.10 is the version used for the repository test run).
- SQLite for safe local development, or PostgreSQL for work against a dedicated disposable instance.
- Existing AI model artifacts under `ai-engine`.

## Install

From the repository root in PowerShell:

```powershell
py -3.10 -m venv backend\venv
backend\venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

Copy `backend/.env.example` to the ignored `backend/.env` file and replace the local JWT placeholder with a random value of at least 32 characters. Attachment storage credentials are only needed when using upload/download. The example database is a local SQLite file; environment variables in the current PowerShell session override `.env` values.

## Start

From `backend`:

```powershell
$env:DATABASE_URL = 'sqlite:///./uniguide_local.db'
$env:JWT_SECRET_KEY = 'local-dev-only-change-this-to-a-random-value-123456'
.\venv\Scripts\python.exe -m alembic upgrade head
.\venv\Scripts\python.exe -m app.seed_data
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

The service listens on port 8000 by default. Swagger UI is `/docs`; OpenAPI JSON is `/openapi.json`. Health endpoints are `/health` and `/health/ready`.

Application startup does not migrate the database. Review [Database migrations](../backend/MIGRATIONS.md) and run Alembic only against a disposable local database during development. `app/init_db.py` is an explicit migration command, not part of server startup.

Staff and admin users are provisioned by a trusted operator using `python -m app.provision_staff` with role and email arguments; the password is read using non-echoing `getpass`. The command refuses non-interactive input and echoed fallback.
