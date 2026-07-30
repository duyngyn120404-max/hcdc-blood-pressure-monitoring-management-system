"""JWT verification dependency — supports both Supabase HS256 and ECC (ES256) keys.

Supabase has two JWT key types:
- Legacy: HS256 — SUPABASE_JWT_SECRET is the raw signing secret (long random string)
- New ECC (P-256): ES256 — SUPABASE_JWT_SECRET is the project ref (short alphanumeric,
  e.g. "dlmyxugtgpysocvebudg"); public key is fetched once from JWKS and cached in-process.

Detection: if the secret is ≤32 chars and alphanumeric-only, treat it as a project ref (ES256).
Otherwise treat it as an HS256 secret.
"""
from __future__ import annotations

import logging
from functools import lru_cache

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from configs.config import settings
from models.exceptions import UnauthorizedError

logger = logging.getLogger(__name__)
_bearer = HTTPBearer(auto_error=False)


def _is_project_ref(secret: str) -> bool:
    """Supabase ECC projects use a short alphanumeric project ref (≤32 chars, no spaces/symbols)."""
    s = secret.strip()
    return len(s) <= 32 and s.isalnum()


@lru_cache(maxsize=1)
def _get_jwks_public_keys(project_ref: str) -> list:
    """Fetch JWKS from Supabase and return list of public keys. Cached for process lifetime."""
    import httpx
    import jwt

    url = f"https://{project_ref}.supabase.co/auth/v1/.well-known/jwks.json"
    try:
        resp = httpx.get(url, timeout=10)
        resp.raise_for_status()
        keys_data = resp.json().get("keys", [])
        return [jwt.algorithms.ECAlgorithm.from_jwk(k) for k in keys_data if k.get("kty") == "EC"]
    except Exception as exc:
        logger.error("Failed to fetch Supabase JWKS from %s: %s", url, exc)
        raise UnauthorizedError("Unable to fetch JWT public keys") from exc


def _decode_hs256(token: str, secret: str) -> dict:
    import jwt as pyjwt
    try:
        return pyjwt.decode(token, secret, algorithms=["HS256"], audience="authenticated")
    except pyjwt.ExpiredSignatureError:
        raise UnauthorizedError("Token has expired")
    except pyjwt.InvalidTokenError as exc:
        raise UnauthorizedError(f"Invalid token: {exc}")


def _decode_es256(token: str, project_ref: str) -> dict:
    import jwt as pyjwt
    public_keys = _get_jwks_public_keys(project_ref)
    if not public_keys:
        raise UnauthorizedError("No EC public keys found in JWKS")
    last_exc: Exception = UnauthorizedError("Invalid token")
    for key in public_keys:
        try:
            return pyjwt.decode(token, key, algorithms=["ES256"], audience="authenticated")
        except pyjwt.ExpiredSignatureError:
            raise UnauthorizedError("Token has expired")
        except pyjwt.InvalidTokenError as exc:
            last_exc = exc
    raise UnauthorizedError(f"Invalid token: {last_exc}")


def _decode(token: str) -> dict:
    secret = settings.SUPABASE_JWT_SECRET
    if not secret:
        raise UnauthorizedError("SUPABASE_JWT_SECRET is not configured")

    if _is_project_ref(secret):
        return _decode_es256(token, project_ref=secret.strip())
    return _decode_hs256(token, secret)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> str:
    """Return the user_id from the Bearer JWT.

    Uses the email claim (matching public.users.id) if present,
    otherwise falls back to the sub (UUID) claim.
    Raises UnauthorizedError (→ HTTP 401) if the token is missing or invalid.
    Supports both Supabase HS256 (legacy) and ES256 (ECC/P-256) key types.
    """
    if credentials is None:
        raise UnauthorizedError("Missing Authorization header")

    payload = _decode(credentials.credentials)

    # users.id is a UUID — use the sub claim (Supabase user UUID)
    user_id: str | None = payload.get("sub")
    if not user_id:
        raise UnauthorizedError("Token missing user identity claim")

    return user_id
