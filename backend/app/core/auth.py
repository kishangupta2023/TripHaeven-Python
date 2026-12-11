import base64
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any

import httpx
import jwt
from fastapi import Request
from jwt import PyJWKClient

from app.core.config import get_settings
from app.core.database import get_db


class AuthError(Exception):
    """Raised when Clerk authentication fails, returning Node-compatible JSON."""

    def __init__(self, message: str = "not authenticated"):
        self.message = message
        super().__init__(message)


def _derive_jwks_url(publishable_key: str) -> str:
    """Derive Clerk JWKS URL from the publishable key (pk_test_... / pk_live_...)."""
    parts = publishable_key.split("_", 2)
    if len(parts) < 3:
        return ""
    encoded = parts[2]
    padding = "=" * (-len(encoded) % 4)
    decoded = base64.b64decode(encoded + padding).decode("utf-8").rstrip("$")
    return f"https://{decoded}/.well-known/jwks.json"


@lru_cache
def _get_jwk_client(jwks_url: str) -> PyJWKClient:
    return PyJWKClient(jwks_url, cache_keys=True)


async def _fetch_clerk_user(user_id: str, secret_key: str) -> dict[str, Any] | None:
    if not secret_key:
        return None
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(
            f"https://api.clerk.com/v1/users/{user_id}",
            headers={"Authorization": f"Bearer {secret_key}"},
        )
        if resp.status_code == 200:
            return resp.json()
    return None


async def get_current_user(request: Request) -> dict[str, Any]:
    """Verify Clerk Bearer JWT and load (or auto-sync) the user from MongoDB."""
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        raise AuthError("not authenticated")

    token = auth_header.removeprefix("Bearer ").strip()
    if not token or token in ("null", "undefined"):
        raise AuthError("not authenticated")

    settings = get_settings()
    jwks_url = settings.clerk_jwks_url or _derive_jwks_url(settings.clerk_publishable_key)
    if not jwks_url:
        raise AuthError("Clerk JWKS URL not configured")

    try:
        jwk_client = _get_jwk_client(jwks_url)
        signing_key = jwk_client.get_signing_key_from_jwt(token)
        payload = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            options={"verify_aud": False},
        )
    except Exception:
        raise AuthError("not authenticated")

    user_id = payload.get("sub")
    if not user_id:
        raise AuthError("not authenticated")

    db = get_db()
    user = await db["users"].find_one({"_id": user_id})

    if not user:
        try:
            clerk_user = await _fetch_clerk_user(user_id, settings.clerk_secret_key)
            if clerk_user:
                emails = clerk_user.get("email_addresses") or []
                email = emails[0].get("email_address", "") if emails else ""
                first = clerk_user.get("first_name") or ""
                last = clerk_user.get("last_name") or ""
                username = f"{first} {last}".strip() or "User"
                now = datetime.now(timezone.utc)
                user = {
                    "_id": clerk_user["id"],
                    "email": email,
                    "username": username,
                    "image": clerk_user.get("image_url") or "",
                    "role": "user",
                    "recentSearchedCities": [],
                    "createdAt": now,
                    "updatedAt": now,
                }
                await db["users"].insert_one(user)
        except Exception as exc:
            print(f"Auto-sync Clerk user error: {exc}")

    if not user:
        raise AuthError("User record not found")

    return user
