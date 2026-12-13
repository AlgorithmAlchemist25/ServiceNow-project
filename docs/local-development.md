# Local development

## Start both services

The included backend environment example uses a fresh local SQLite database. It does not require a Supabase database or storage credentials for ordinary ticket workflows. Copy `backend/.env.example` to `backend/.env` if you want a persistent local setup, then replace the JWT placeholder with a random local-only value. Keep the `.env` file private.

In terminal one, from the repository root:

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

In terminal two at the repository root:

```powershell
npm ci
$env:NEXT_PUBLIC_API_BASE_URL = 'http://localhost:8000'
npm run dev
```

The frontend is at `http://localhost:3000`; FastAPI Swagger is at `http://localhost:8000/docs`.

The default local workflow uses SQLite. For PostgreSQL-specific work, use a dedicated disposable local instance and set `DATABASE_URL` explicitly in that terminal. Server startup does not apply migrations. Never use a production Supabase URL for local development or migration rehearsal.

## User accounts

Student self-registration is disabled until an authoritative university identity source is integrated. The local seed command creates department, category, and routing data only; it creates no users. Staff and admins can be provisioned by a trusted operator using the interactive staff provisioning command. A student account must come from a verified university identity workflow, which is not connected yet. The frontend offers real login and profile retrieval but no mock role selector or bypass.

To create local admin and staff test accounts, open another PowerShell terminal, point it at the same local SQLite file, and run the commands below. Passwords are entered interactively and are not accepted as command-line arguments.

```powershell
Set-Location backend
$env:DATABASE_URL = 'sqlite:///./uniguide_local.db'
$env:JWT_SECRET_KEY = 'local-dev-only-change-this-to-a-random-value-123456'
.\venv\Scripts\python.exe -m app.provision_staff --email admin@example.edu --full-name 'Local Admin' --role ADMIN
.\venv\Scripts\python.exe -m app.provision_staff --email staff@example.edu --full-name 'Local Staff' --role STAFF --department 'Academic Office'
```

Use the local addresses and passwords you choose when signing in. The command above does not create a student account or bypass student identity verification.

### Student login testing (development only)

Real student registration remains disabled until the university connects an authoritative identity verification service. To test the existing student login and dashboard locally, `app.provision_student` provides an explicitly test-only path. It requires `APP_ENV=development`, an existing file-backed SQLite database, and an interactive terminal. It rejects PostgreSQL, in-memory databases, and missing database files, never updates an existing account, and asks for the password without echoing it. The provisioned account's `is_identity_verified` flag is set only so the local student workflow can be exercised; this is **not** university identity verification and must never be used to create production or real student accounts.

From a PowerShell terminal, point the command at the same initialized local SQLite database used by the backend. Use a fresh local-only `JWT_SECRET_KEY` of at least 32 characters; do not reuse a production signing secret. Explicitly override the database URL so this command cannot use a PostgreSQL/Supabase target. Keep the variables in this session so the backend started below uses the same local signing key:

```powershell
Set-Location backend
$env:APP_ENV = 'development'
$env:DATABASE_URL = 'sqlite:///./uniguide_local.db'
$jwtSecret = Read-Host 'Enter a fresh local-only JWT secret (32+ characters)' -AsSecureString
$env:JWT_SECRET_KEY = [System.Net.NetworkCredential]::new('', $jwtSecret).Password
.\venv\Scripts\python.exe -m app.provision_student --email student@example.test --full-name 'Local Test Student' --university-id LOCAL-STUDENT-01
# After the account is created, start the backend in this same terminal.
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

The command requires secure interactive password entry and prints a `TEST-ONLY` warning when it creates the new account. It refuses duplicate email addresses or university identifiers instead of changing any existing user. Use a unique test identity and the exact same SQLite database URL for the backend when logging in. In a second terminal at the repository root, run `$env:NEXT_PUBLIC_API_BASE_URL = 'http://localhost:8000'` followed by `npm run dev`, then open `http://localhost:3000` and sign in with the test student's email (or university ID) and chosen password. Login redirects a STUDENT account to `/student`. The development test flag has no production identity value.

## Storage

Attachment APIs require Supabase configuration and the private `ticket-attachments` bucket. Without it, the API starts normally and attachment operations return a clear `503` response. Uploads validate extension, content type, file size, and signatures; reads and downloads enforce the authenticated student's ownership or staff authorization. Download links are short-lived. Automated API tests mock storage; a real Supabase storage service is not part of local tests.

## Shutdown and data safety

Use a disposable database. Do not delete, truncate, reset, or migrate a shared/production database as part of local development. Keep database, JWT, and Supabase secrets out of shell history and Git.
