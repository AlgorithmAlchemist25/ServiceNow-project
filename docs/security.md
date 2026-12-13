# Security controls

- Passwords use Argon2id. Staff/admin provisioning prompts through `getpass`, rejects non-interactive input, and fails closed if terminal echo cannot be disabled.
- Authentication uses backend-managed JWTs with expiry, a required JTI, database-backed active/role/identity checks, and revocation on logout.
- Unknown users trigger dummy Argon2 work; wrong-password, inactive, and unverified student failures share the same generic 401 body. Signup returns a fixed generic 503 and does not query or create accounts until a real identity workflow exists.
- Signup and login are independently rate-limited. Development may use process-local memory storage. Production startup rejects memory storage and requires shared Redis for all workers.
- SlowAPI keys from the ASGI peer address and ignores arbitrary forwarded IP headers. Configure trusted proxy handling only for known proxy IPs; strip incoming client-forwarded headers at the edge.
- The frontend keeps bearer tokens in memory only. A browser reload requires login again. Use HTTPS for every non-local environment.
- Student APIs scope records to the current user. Student ticket history returns public student-created events and status-only transitions; internal notes and assignment events are omitted. Student messages query only explicitly public records. Staff/admin notes default private; staff public replies require an explicit public flag.
- Staff APIs scope tickets to the staff member's department and assignment for full details/actions. Ticket claiming is a conditional database update and rejects competing claims.
- Admin APIs require an active ADMIN database role. Admin assignment validates same-department available staff. Ticket transitions are checked by the backend.
- AI results never create tickets. Student confirmation is explicit, idempotent, and includes the exact category plus department IDs shown during review. A changed routing map causes a conflict and requires new analysis.
- Supabase attachment URLs are short-lived and created only after ownership/role checks. Keep the bucket private and server key backend-only.
- CORS uses an explicit origin list; wildcard origins are rejected in production.

## Remaining security work before deployment

University SSO/roster verification is unavailable, so registration and unverified student login remain blocked. Configure and exercise Redis, trusted proxy settings, HTTPS, Supabase private storage policy, production secret management, and monitoring. Rehearse the migration against a disposable copy of the actual PostgreSQL history. Review token-revocation row retention and operational cleanup before long-lived deployment.
