# Deployment readiness checklist

This guide prepares a controlled deployment; it does not authorize or perform deployment. UniGuide is not production-ready while the identity, infrastructure, and migration items below are incomplete.

## Backend

- [ ] Configure production `DATABASE_URL` through a secret manager; confirm TLS and least-privilege DB credentials.
- [ ] Confirm the exact PostgreSQL Alembic revision and schema; restore a backup to a disposable production-like database and rehearse the full upgrade.
- [ ] Configure a strong `JWT_SECRET_KEY` (at least 32 characters) and consistent positive token expiry across instances.
- [ ] Set `APP_ENV=production` and configure `AUTH_RATE_LIMIT_STORAGE_URI` to shared Redis (`rediss://` preferred across networks); set and test login/signup limits.
- [ ] Configure trusted proxy IPs at the ASGI server/edge. Strip untrusted forwarded headers. Confirm throttling by real client identity.
- [ ] Set `CORS_ALLOWED_ORIGINS` to explicit HTTPS frontend origins. Do not use wildcard origins.
- [ ] Configure backend-only Supabase URL and secret; confirm the attachment bucket is private, policies are least-privilege, and signed links expire.
- [ ] Validate health/readiness checks, structured redacted logs, error monitoring, secret rotation, backups, and restore process.
- [ ] Define retention/cleanup for revoked JWT records and ticket attachment/data retention.

## Frontend

- [ ] Configure `NEXT_PUBLIC_API_BASE_URL` to the HTTPS API origin. It is public configuration, not a secret.
- [ ] Build and serve with the chosen supported Node/Next deployment target.
- [ ] Verify HTTPS and browser CORS in a staging environment.
- [ ] Decide whether the memory-only bearer session's sign-in-after-refresh behavior is acceptable or implement a reviewed HttpOnly-cookie plus CSRF design.

## AI and university workflow

- [ ] Validate the existing fitted artifacts and mapping against approved sample cases; do not report unmeasured accuracy.
- [ ] Obtain the authentic processed training file required by the existing test pipeline, if that pipeline is part of release acceptance.
- [ ] Implement university-approved SSO/roster verification before enabling student registration or unverified accounts.
- [ ] Define human escalation ownership for wellbeing and other review-required recommendations.

## Release decision

Only after the blocking items are complete, the full tests pass (including the authentic AI data dependency), a staging browser workflow is reviewed, and the database owner approves the migration rehearsal should a separate authorized release process be considered. No deployment or production migration was run in this task.
