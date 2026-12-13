# API reference

FastAPI is the authoritative API contract. The interactive schema is served by `/docs`; the machine-readable schema is `/openapi.json`.

## Authentication

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/auth/signup` | Fixed generic 503 while university identity verification is unavailable; no account is created. |
| POST | `/api/auth/login` | Authenticate by email or university identifier; returns bearer token and user profile. |
| GET | `/api/auth/me` | Retrieve the active database-backed profile. |
| GET | `/api/auth/profile` | Profile alias. |
| POST | `/api/auth/logout` | Revoke the current access token until expiry. |

## Student

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/concerns/analyze` | Analyze a concern or its clarification. Never creates a ticket. |
| POST | `/api/tickets/` | Create one or more tickets after `confirmed=true`, using `Idempotency-Key` and `confirmed_routes` containing the reviewed category and department ID for every recommendation. |
| GET | `/api/tickets/my` | Paginated own-ticket list. |
| GET | `/api/tickets/{ticket_id}` | Owned ticket details, safe history, and attachment metadata. |
| GET/POST | `/api/tickets/{ticket_id}/messages` | Read public messages / send a student message. |
| POST | `/api/tickets/{ticket_id}/attachments` | Upload a private file (5 MB maximum; supported PDF, PNG, JPG, DOCX). |
| GET | `/api/tickets/{ticket_id}/attachments/{attachment_id}/download` | Generate an authorized short-lived signed link. |
| GET/POST | `/api/tickets/{ticket_id}/feedback` | Read or submit feedback after resolution. |

Ticket creation is bound to the exact department IDs returned by analysis. A stale category-to-department mapping returns 409; reanalyze and review before retrying. Retrying the same student and idempotency key with the same concern returns the existing submission.

## Staff

`GET /api/staff/me`, `GET /api/staff/tickets`, `POST /api/staff/tickets/{id}/claim`, `PATCH /api/staff/tickets/{id}/assign`, `PATCH /api/staff/tickets/{id}/status`, `GET /api/staff/tickets/{id}`, and staff message and attachment download routes are department-scoped. Staff can claim only an available unassigned ticket in their department. Staff status changes are restricted to the transition table in the API implementation. Staff messages are internal by default; public replies require an explicit `is_internal=false`.

## Admin

`/api/admin/users`, `/staff`, `/departments`, `/categories`, `/routing-rules`, `/tickets`, `/feedback`, and `/analytics` provide admin-only management and reporting. List APIs use offset/limit pagination where applicable. Admin ticket updates enforce status transitions and same-department staff assignment.

All protected requests use `Authorization: Bearer <access_token>`. Signup/login are independently rate-limited. Backend role checks must not be replaced by frontend checks.
