# Known limitations

- Student registration is blocked until a real university identity provider or authoritative roster verification workflow is approved and integrated. Existing unverified students also cannot sign in. No email or SSO provider has been invented.
- Frontend bearer tokens live only in memory. Page refresh clears the session. Moving to HttpOnly cookies would require coordinated backend cookie and CSRF design.
- Production requires a reachable shared Redis instance for auth rate limiting. Multi-worker production behavior with process-local `memory://` is intentionally rejected.
- Rate limiting currently keys off the ASGI peer address. A reverse proxy must be explicitly trusted and must strip client-supplied forwarded headers before writing canonical forwarding information.
- Real PostgreSQL migration lineage has not been rehearsed. SQLite disposable migrations cannot prove compatibility with an existing Supabase/PostgreSQL revision graph.
- Supabase private storage credentials, bucket policy, TLS, and error monitoring need deployment configuration and operational validation.
- AI service and triage tests pass. The full AI suite currently fails collection in the backend test environment because pandas is not installed there, although it is declared in `ai-engine/requirements.txt`. Baseline tests additionally need four absent authentic processed CSV inputs (`train.csv`, `validation.csv`, `test.csv`, and the preserved `official_source_test.csv`). No replacement dataset was created. Runtime uses the existing fitted model artifacts.
- No browser automation test framework is configured. Backend workflow tests and frontend API-client unit tests pass, but full browser student/staff/admin journeys were not run.
- JWT revocation rows need an operational expiry cleanup/retention policy before a long-running production rollout.
- Performance has only been checked through functional pagination and aggregate queries, not production-scale load testing.
