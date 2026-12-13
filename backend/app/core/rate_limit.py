"""Validated shared SlowAPI rate limiting for public authentication endpoints."""

from __future__ import annotations

from dataclasses import dataclass
import os
from typing import Mapping
from urllib.parse import urlsplit

from limits.storage import storage_from_string
from limits.util import parse
from slowapi import Limiter
from slowapi.util import get_remote_address


@dataclass(frozen=True)
class RateLimitSettings:
    signup_limit: str
    login_limit: str
    storage_uri: str


def validate_rate_limit_configuration(
    environ: Mapping[str, str],
) -> RateLimitSettings:
    """Validate limits and storage without logging potentially credentialed URIs."""
    configured_limits: dict[str, str] = {}
    for key, default in (
        ("AUTH_SIGNUP_RATE_LIMIT", "5/minute"),
        ("AUTH_LOGIN_RATE_LIMIT", "10/minute"),
    ):
        value = environ.get(key, default).strip()
        try:
            parsed = parse(value)
        except Exception:
            raise RuntimeError(
                f"{key} must be a valid positive SlowAPI limit, such as 5/minute."
            ) from None
        if parsed.amount < 1:
            raise RuntimeError(f"{key} must allow at least one request per period.")
        configured_limits[key] = value

    storage_uri = environ.get("AUTH_RATE_LIMIT_STORAGE_URI", "memory://").strip()
    parsed_uri = urlsplit(storage_uri)
    if parsed_uri.scheme not in {"memory", "redis", "rediss"}:
        raise RuntimeError(
            "AUTH_RATE_LIMIT_STORAGE_URI must use memory://, redis://, or rediss://."
        )
    if parsed_uri.scheme == "memory" and storage_uri != "memory://":
        raise RuntimeError("AUTH_RATE_LIMIT_STORAGE_URI must be exactly memory:// for local storage.")
    if parsed_uri.scheme in {"redis", "rediss"} and not parsed_uri.hostname:
        raise RuntimeError("AUTH_RATE_LIMIT_STORAGE_URI must include a Redis host.")
    if parsed_uri.scheme in {"redis", "rediss"}:
        try:
            port = parsed_uri.port
        except ValueError:
            raise RuntimeError("AUTH_RATE_LIMIT_STORAGE_URI has an invalid Redis port.") from None
        if port is not None and not 1 <= port <= 65535:
            raise RuntimeError("AUTH_RATE_LIMIT_STORAGE_URI has an invalid Redis port.")

    app_env = environ.get("APP_ENV", "development").strip().lower()
    if app_env in {"prod", "production"} and parsed_uri.scheme == "memory":
        raise RuntimeError(
            "Production requires shared Redis rate-limit storage; memory:// is process-local."
        )

    try:
        # Construction validates the URI syntax and driver configuration without
        # issuing a network request. Do not include the URI in error messages.
        storage_from_string(storage_uri)
    except Exception:
        raise RuntimeError(
            "AUTH_RATE_LIMIT_STORAGE_URI is not a valid configured storage URI."
        ) from None

    return RateLimitSettings(
        signup_limit=configured_limits["AUTH_SIGNUP_RATE_LIMIT"],
        login_limit=configured_limits["AUTH_LOGIN_RATE_LIMIT"],
        storage_uri=storage_uri,
    )


_SETTINGS = validate_rate_limit_configuration(os.environ)
AUTH_SIGNUP_RATE_LIMIT = _SETTINGS.signup_limit
AUTH_LOGIN_RATE_LIMIT = _SETTINGS.login_limit
AUTH_RATE_LIMIT_STORAGE_URI = _SETTINGS.storage_uri

# get_remote_address uses the ASGI client's peer address. Forwarded headers are
# ignored unless trusted proxy middleware rewrites request.client upstream.
limiter = Limiter(
    key_func=get_remote_address,
    storage_uri=AUTH_RATE_LIMIT_STORAGE_URI,
    headers_enabled=True,
)
