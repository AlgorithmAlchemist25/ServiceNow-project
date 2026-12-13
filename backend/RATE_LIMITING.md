# Authentication rate limiting deployment settings

Signup and login use independent SlowAPI limits. Local development and tests may use `AUTH_RATE_LIMIT_STORAGE_URI=memory://`; the limiter refuses that process-local store when `APP_ENV=production`.

For production, set `APP_ENV=production`, choose appropriate values for `AUTH_SIGNUP_RATE_LIMIT` and `AUTH_LOGIN_RATE_LIMIT`, and configure `AUTH_RATE_LIMIT_STORAGE_URI` with a shared Redis store. Use `redis://` only on a protected private network or `rediss://` with TLS. Inject the URI and any credentials from the deployment secret manager; do not put credentialed URIs in logs, source files, command history, or support output. Redis must be reachable by every API worker/instance and must be monitored for availability, capacity, and eviction behavior.

The limiter keys requests by the ASGI peer address and ignores arbitrary `X-Forwarded-For` headers. Behind a reverse proxy, configure Uvicorn/ASGI proxy handling to trust only the proxy IPs or CIDRs that are actually controlled by the university. The proxy must strip client-supplied forwarded headers and write its own canonical value. Do not trust `*` or directly accept forwarded headers from the public internet. If the proxy is not configured as trusted, users may share the proxy address for rate-limit purposes; this is safer than allowing spoofed client IPs to bypass limits.

Invalid limit expressions, unsupported storage schemes, missing Redis hosts, and production use of memory storage fail during application import/startup without printing the storage URI.
