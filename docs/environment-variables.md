# Environment variable reference

Names only; put values in a local ignored environment file or inject them through the deployment secret manager. Never expose credential values in tickets, logs, screenshots, or frontend variables.

| Variable | Used by | Notes |
|---|---|---|
| `DATABASE_URL` | Backend, Alembic | Use `sqlite:///./uniguide_local.db` for local development or a PostgreSQL URL for a dedicated disposable instance. Never point local Alembic commands at production. |
| `JWT_SECRET_KEY` | Backend | Required, at least 32 characters, secret. |
| `JWT_ALGORITHM` | Backend | Defaults to `HS256`; keep consistent across service instances. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Backend | Defaults to 60; configure a positive duration. |
| `SUPABASE_URL` | Backend storage | Optional until attachment upload/download is used; then set the Supabase project endpoint. |
| `SUPABASE_SECRET_KEY` | Backend storage | Optional until attachment upload/download is used; private server credential, never expose to the browser. |
| `CORS_ALLOWED_ORIGINS` | Backend | Comma-separated explicit browser origins; production must not use `*`. |
| `APP_ENV` | Backend | Set to `production` in production; triggers production configuration checks. |
| `AUTH_SIGNUP_RATE_LIMIT` | Backend | SlowAPI limit expression; local default `5/minute`. |
| `AUTH_LOGIN_RATE_LIMIT` | Backend | SlowAPI limit expression; local default `10/minute`. |
| `AUTH_RATE_LIMIT_STORAGE_URI` | Backend | Local `memory://`; production requires shared `redis://` or TLS `rediss://`. Credentialed values are secrets. |
| `NEXT_PUBLIC_API_BASE_URL` | Frontend | Public API origin, for example local `http://localhost:8000`; never include credentials. |

The backend also loads local `backend/.env` via python-dotenv. Do not commit `.env` files. `backend/.env.example` contains local placeholders and SQLite settings. Supabase storage uses the private `ticket-attachments` bucket; verify bucket privacy and access policy outside the source code.
